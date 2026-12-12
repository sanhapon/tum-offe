"""Parallel 3D Toon + 2.5D Round-Head Lip-Sync Puppet Renderer (0.00 THB/video)."""
from __future__ import annotations

import base64
import json
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from .renderer import FONTS_DIR, _build_top_overlay_png, _ffmpeg_bin, _write_ass_overlay

STAGE_HTML = Path(__file__).resolve().parent / "toon3d_stage.html"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _find_chrome() -> str | None:
    if os.path.exists(MAC_CHROME):
        return MAC_CHROME
    for cand in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cand)
        if found:
            return found
    return None


def _render_worker(args: tuple[int, str, str, int, int, int, int, str]) -> int:
    wid, stage_html, timeline_path, width, height, f_start, f_end, tmp_dir = args
    data = json.loads(Path(timeline_path).read_text(encoding="utf-8"))
    chrome_path = _find_chrome()

    chrome_args = ["--use-gl=angle", "--disable-dev-shm-usage"]
    if sys.platform == "linux":
        chrome_args.extend(["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--no-sandbox"])
    else:
        chrome_args.append("--enable-gpu-rasterization")

    launch_kwargs: dict[str, Any] = {
        "headless": True,
        "args": chrome_args,
    }
    if chrome_path:
        launch_kwargs["executable_path"] = chrome_path

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        page.goto(f"file://{stage_html}")
        page.evaluate("([d, w, h]) => window.bootHeadless(d, w, h)", [data, width, height])

        for fi in range(f_start, f_end):
            page.evaluate("(i) => window.renderFrame(i)", fi)
            res = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 93})
            out_file = Path(tmp_dir) / f"f_{fi:05d}.jpg"
            out_file.write_bytes(base64.b64decode(res["data"]))

        browser.close()
    return f_end - f_start


def render_toon3d_video(
    timeline_data: dict[str, Any],
    timeline_path: Path,
    audio_mix_wav: Path,
    out_dir: Path,
    width: int = 720,
    height: int = 1280,
    workers: int = 4,
) -> tuple[Path, Path]:
    """Render full 2.5D/3D Lip-Sync animated video + HarfBuzz Thai top header -> final MP4."""
    fps = int(timeline_data["fps"])
    total_frames = int(timeline_data["total_frames"])
    slug = timeline_data.get("episode_slug", "episode")
    final_mp4 = out_dir / f"p3go_toon3d_{slug}_{height}p_{fps}fps.mp4"

    tmp_dir = tempfile.mkdtemp(prefix="p3go_toon3d_")
    try:
        chunk = math.ceil(total_frames / workers)
        jobs = []
        for w in range(workers):
            s = w * chunk
            e = min(total_frames, (w + 1) * chunk)
            if s < e:
                jobs.append((w, str(STAGE_HTML), str(timeline_path), width, height, s, e, tmp_dir))

        ctx = mp.get_context("spawn")
        with ctx.Pool(len(jobs)) as pool:
            list(pool.imap_unordered(_render_worker, jobs))

        overlay_png = _build_top_overlay_png(out_dir / "top_overlay.png", width=width, height=height)
        overlay_ass = _write_ass_overlay(timeline_data["timeline"], out_dir / "overlay.ass", width=1080, height=1920)

        ass_escaped = str(overlay_ass.resolve()).replace("\\", "/").replace(":", "\\:")
        fonts_escaped = str(FONTS_DIR.resolve()).replace("\\", "/").replace(":", "\\:")

        filter_complex = (
            f"[0:v][1:v]overlay=0:0:shortest=1,"
            f"ass='{ass_escaped}':fontsdir='{fonts_escaped}'[vout]"
        )

        ffmpeg = _ffmpeg_bin()
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(Path(tmp_dir) / "f_%05d.jpg"),
            "-loop",
            "1",
            "-i",
            str(overlay_png),
            "-i",
            str(audio_mix_wav),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "2:a",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-maxrate",
            "7M",
            "-bufsize",
            "14M",
            "-pix_fmt",
            "yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(final_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        preview_png = out_dir / "preview_frame.png"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                "1.2",
                "-i",
                str(final_mp4),
                "-frames:v",
                "1",
                "-update",
                "1",
                str(preview_png),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return final_mp4, preview_png
