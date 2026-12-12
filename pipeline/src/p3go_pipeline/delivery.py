"""Phase 2 Cloud Delivery: Cloudflare R2 upload + Resend email download link + Telegram alert."""
from __future__ import annotations

import html
import os
from pathlib import Path

import boto3
import httpx
from botocore.config import Config


def upload_mp4_to_r2(mp4_path: Path, object_key: str) -> str:
    """Upload rendered MP4 to Cloudflare R2 (0 egress fee) and return the public download URL."""
    account_id = os.getenv("R2_ACCOUNT_ID", "").strip()
    access_key = os.getenv("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = os.getenv("R2_BUCKET_NAME", "").strip()
    public_base = os.getenv("R2_PUBLIC_BASE_URL", "").strip().rstrip("/")

    if not all([account_id, access_key, secret_key, bucket, public_base]):
        raise RuntimeError(
            "Missing R2 env vars: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME, R2_PUBLIC_BASE_URL"
        )

    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
        config=Config(signature_version="s3v4"),
    )

    filename = mp4_path.name
    s3.upload_file(
        str(mp4_path),
        bucket,
        object_key,
        ExtraArgs={
            "ContentType": "video/mp4",
            "ContentDisposition": f'attachment; filename="{filename}"',
            "CacheControl": "public, max-age=604800",
        },
    )
    return f"{public_base}/{object_key.lstrip('/')}"


def send_download_email(
    to_email: str,
    title_th: str,
    download_url: str,
    duration_sec: float,
    prompt_preview: str = "",
) -> dict[str, object]:
    """Send a clean Thai HTML email with the R2 download link via Resend (never attach MP4 directly)."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    from_email = os.getenv("RESEND_FROM_EMAIL", "P3GO <noreply@p3go.com>").strip()

    if not api_key:
        raise RuntimeError("Missing RESEND_API_KEY environment variable.")

    safe_title = html.escape(title_th)
    safe_url = html.escape(download_url, quote=True)
    safe_prompt = html.escape(prompt_preview[:180])

    html_body = f"""<!doctype html>
<html lang="th">
<body style="margin:0;padding:0;background:#09090b;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#f4f4f5;">
  <div style="max-width:540px;margin:0 auto;padding:32px 20px;">
    <div style="background:#18181b;border:1px solid #27272a;border-radius:16px;padding:28px;">
      <div style="font-size:20px;font-weight:800;letter-spacing:-0.02em;margin-bottom:16px;">
        P3<span style="color:#fb923c;">GO</span>
      </div>
      <h1 style="margin:0 0 10px;font-size:22px;line-height:1.35;color:#ffffff;">
        คลิปของคุณพร้อมดาวน์โหลดแล้ว! 🎬
      </h1>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.6;color:#d4d4d8;">
        เรื่อง: <strong style="color:#ffffff;">{safe_title}</strong> ({duration_sec:.1f} วินาที · แนวตั้ง 9:16 พร้อมลง TikTok / Reels / Shorts)
      </p>
      {f'<p style="margin:0 0 20px;padding:12px 14px;background:#09090b;border-radius:10px;font-size:13px;color:#a1a1aa;">ไอเดียที่คุณส่งมา: &ldquo;{safe_prompt}&rdquo;</p>' if safe_prompt else ''}
      <div style="text-align:center;margin:24px 0;">
        <a href="{safe_url}" style="display:inline-block;background:linear-gradient(90deg,#f97316,#ec4899);color:#ffffff;text-decoration:none;font-weight:700;font-size:15px;padding:14px 28px;border-radius:12px;">
          ดาวน์โหลดวิดีโอ MP4 ฟรี →
        </a>
      </div>
      <p style="margin:18px 0 0;font-size:12px;line-height:1.6;color:#71717a;">
        ลิงก์ดาวน์โหลดนี้จะใช้งานได้เป็นเวลา <strong>7 วัน</strong> หากกดปุ่มไม่ได้ให้คัดลอกลิงก์ด้านล่าง:<br/>
        <a href="{safe_url}" style="color:#fb923c;word-break:break-all;">{safe_url}</a>
      </p>
    </div>
    <p style="text-align:center;font-size:11px;color:#52525b;margin-top:16px;">
      ส่งจาก P3GO (p3go.com) — สร้างคลิปการ์ตูนพากย์ไทยแนวตั้งด้วย AI
    </p>
  </div>
</body>
</html>"""

    resp = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": from_email,
            "to": [to_email],
            "subject": f"🎬 คลิปของคุณพร้อมแล้ว: {title_th} (P3GO)",
            "html": html_body,
        },
        timeout=30.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Resend API error ({resp.status_code}): {resp.text[:300]}")
    return resp.json()


def notify_telegram(message: str) -> None:
    """Optional operational alert to Telegram (stuck/failed job or daily cap reached)."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    try:
        httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message[:3500]},
            timeout=10.0,
        )
    except Exception:
        pass
