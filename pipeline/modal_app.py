"""Phase 2 Scale-to-Zero Cloud Worker on Modal.com (0 THB/month idle).

Deploy:
    cd pipeline
    .venv/bin/modal setup
    .venv/bin/modal deploy modal_app.py

Test directly from CLI:
    .venv/bin/modal run modal_app.py --prompt "ตั้มลืมเซฟงานตอน 17:59" --email "you@example.com"
"""
from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import Header, HTTPException
import modal

APP_NAME = "p3go-video-worker"
BKK_TZ = timezone(timedelta(hours=7))

ROOT_DIR = Path(__file__).resolve().parent

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libass9")
    .pip_install(
        "google-genai>=1.15.0",
        "langgraph>=0.4.0",
        "numpy>=2.0.0",
        "pillow>=11.0.0",
        "pydantic>=2.10.0",
        "python-dotenv>=1.0.1",
        "rich>=13.9.0",
        "scipy>=1.14.0",
        "edge-tts>=7.0.0",
        "playwright>=1.50.0",
        "boto3>=1.35.0",
        "fastapi>=0.115.0",
        "httpx>=0.28.0",
    )
    .run_commands("playwright install --with-deps chromium")
    .add_local_dir(str(ROOT_DIR / "src"), remote_path="/app/src")
    .add_local_dir(str(ROOT_DIR / "assets"), remote_path="/app/assets")
    .env({"PYTHONPATH": "/app/src"})
)

app = modal.App(APP_NAME, image=image)
p3go_secrets = modal.Secret.from_name("p3go-secrets")
daily_quota = modal.Dict.from_name("p3go-daily-quota", create_if_missing=True)

DEFAULT_PROMPTS_BY_CREATOR_TYPE: dict[str, str] = {
    "comedy": "ตั้มแอบอู้งานตอนบ่ายในออฟฟิศ แต่ดันลืมปิดแชร์หน้าจอตอนบอสเดินเข้ามาดูพอดี",
    "review_shop": "รีวิวแก้วกาแฟเก็บความเย็นสุดฮิตในออฟฟิศ จนเพื่อนร่วมงานและบอสแย่งกันสั่งตาม",
    "storytelling": "เรื่องเล่าชีวิตพนักงานออฟฟิศตอนอยู่ทำงานดึกคนเดียวแล้วได้ยินเสียงแปลกๆ จากห้องประชุม",
    "education": "3 ทริกออมเงินง่ายๆ สำหรับมนุษย์เงินเดือนที่เงินหมดตั้งแต่วันที่ 10 ของทุกเดือน",
}


def _today_bkk() -> str:
    return datetime.now(BKK_TZ).strftime("%Y-%m-%d")


@app.function(
    cpu=4.0,
    memory=4096,
    timeout=300,
    secrets=[p3go_secrets],
)
def render_and_deliver(
    job_id: str,
    email: str,
    prompt: str,
    creator_type: str = "comedy",
    mode: str = "toon3d",
) -> dict[str, Any]:
    """Run the 5-stage LangGraph pipeline -> Upload MP4 to R2 -> Send download link via Resend."""
    from p3go_pipeline.delivery import notify_telegram, send_download_email, upload_mp4_to_r2
    from p3go_pipeline.graph import build_pipeline_graph

    effective_prompt = (prompt or "").strip() or DEFAULT_PROMPTS_BY_CREATOR_TYPE.get(
        creator_type, DEFAULT_PROMPTS_BY_CREATOR_TYPE["comedy"]
    )

    work_dir = Path(tempfile.mkdtemp(prefix=f"p3go_{job_id}_"))
    try:
        graph = build_pipeline_graph()
        final_state = graph.invoke(
            {
                "user_prompt": effective_prompt,
                "mode": mode,
                "llm_provider": "auto",
                "tts_provider": "edge" if mode in ("toon3d", "free") else "gemini",
                "output_dir": str(work_dir),
                "max_qa_retries": 2,
                "fps": 30 if mode in ("toon3d", "free") else 60,
                "resolution": (720, 1280) if mode in ("toon3d", "free") else (1080, 1920),
                "logs": [],
                "estimated_cost_thb": 0.0,
            }
        )

        story = final_state["story"]
        video_path = Path(final_state["video_path"])
        duration_sec = float(final_state["total_duration_sec"])

        date_prefix = _today_bkk()
        object_key = f"renders/{date_prefix}/{job_id}_{story.episode_slug}.mp4"
        download_url = upload_mp4_to_r2(video_path, object_key)

        send_download_email(
            to_email=email,
            title_th=story.title_th,
            download_url=download_url,
            duration_sec=duration_sec,
            prompt_preview=effective_prompt,
        )

        result = {
            "ok": True,
            "job_id": job_id,
            "title_th": story.title_th,
            "duration_sec": duration_sec,
            "download_url": download_url,
            "logs": final_state.get("logs", []),
        }
        print(f"[p3go:delivered] job={job_id} email={email} url={download_url}")
        return result

    except Exception as exc:
        err_msg = f"❌ P3GO Render Failed\njob={job_id}\nemail={email}\nerror={exc}"
        print(err_msg)
        notify_telegram(err_msg)
        raise
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


@app.function(secrets=[p3go_secrets])
@modal.fastapi_endpoint(method="POST")
def trigger_render(
    payload: dict[str, Any],
    x_p3go_secret: str = Header(default=""),
) -> dict[str, Any]:
    """Fast webhook called by p3go.com Cloudflare Worker (returns in <100ms)."""
    from p3go_pipeline.delivery import notify_telegram

    expected_secret = os.getenv("MODAL_WEBHOOK_SECRET", "").strip()
    if expected_secret:
        if x_p3go_secret.strip() != expected_secret:
            raise HTTPException(status_code=401, detail="Unauthorized")

    email = str(payload.get("email", "")).strip().lower()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email is required")

    # Daily Global Cap (Budget Kill-Switch)
    max_daily = int(os.getenv("MAX_DAILY_JOBS", "30"))
    today_key = f"jobs:{_today_bkk()}"
    current_count = int(daily_quota.get(today_key, 0))
    if current_count >= max_daily:
        notify_telegram(f"⚠️ P3GO Daily Cap reached ({current_count}/{max_daily}) on {_today_bkk()}")
        return {"ok": False, "queued": False, "reason": "daily_cap_reached"}

    daily_quota[today_key] = current_count + 1

    job_id = uuid.uuid4().hex[:10]
    prompt = str(payload.get("video_concept") or payload.get("prompt") or "").strip()[:500]
    creator_type = str(payload.get("creator_type") or "comedy").strip()
    mode = str(payload.get("mode") or "toon3d").strip()
    if mode not in ("toon3d", "free"):
        mode = "toon3d"

    render_and_deliver.spawn(
        job_id=job_id,
        email=email,
        prompt=prompt,
        creator_type=creator_type,
        mode=mode,
    )

    return {
        "ok": True,
        "queued": True,
        "job_id": job_id,
        "daily_count": current_count + 1,
        "daily_limit": max_daily,
    }


@app.local_entrypoint()
def main(
    prompt: str = "ตั้มแอบลาป่วยไปเดินห้างแล้วลืมตัวโพสต์รูป บอสมากดไลก์พร้อมคอมเมนต์",
    email: str = "",
    mode: str = "toon3d",
) -> None:
    if not email:
        raise SystemExit("Please pass --email you@example.com to test end-to-end R2 + Resend delivery.")
    job_id = f"cli_{uuid.uuid4().hex[:6]}"
    res = render_and_deliver.remote(job_id=job_id, email=email, prompt=prompt, mode=mode)
    print(res)
