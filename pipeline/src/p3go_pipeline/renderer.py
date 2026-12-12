"""Stage 5: Deterministic 1080x1920 60 FPS Video Renderer (Pillow Top-Scrim + libass HarfBuzz Thai + FFmpeg)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"


def _ffmpeg_bin() -> str:
    return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def _format_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def _wrap_thai_headline(text: str, max_chars: int = 22) -> str:
    """Wrap long Thai headlines into at most 2 balanced lines at spaces (or mid-point)."""
    clean = " ".join(text.strip().split())
    if len(clean) <= max_chars:
        return clean

    # Try splitting at the space closest to the middle
    mid = len(clean) // 2
    spaces = [i for i, ch in enumerate(clean) if ch == " "]
    if spaces:
        best = min(spaces, key=lambda idx: abs(idx - mid))
        if 6 <= best <= len(clean) - 5:
            return f"{clean[:best]}\\N{clean[best + 1:]}"
    return clean


def _build_top_overlay_png(out_path: Path, width: int = 1080, height: int = 1920) -> Path:
    """Create a sleek top gradient scrim (leaves bottom 100% clean for TikTok/Reels UI)."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Smooth dark gradient over top ~21.5% for guaranteed headline readability at any resolution
    grad_h = int(round(height * 0.215))
    for y in range(grad_h):
        t = y / float(max(1, grad_h))
        alpha = int(round(220 * ((1.0 - t) ** 1.5)))
        draw.line([(0, y), (width, y)], fill=(9, 10, 16, alpha))

    overlay.save(out_path, format="PNG")
    return out_path


def _ass_rounded_rect(x: int, y: int, w: int, h: int, r: int) -> str:
    """Return ASS vector drawing commands (\\p1) for a crisp rounded pill rectangle."""
    r = min(r, w // 2, h // 2)
    k = int(round(r * 0.5522847))
    x0, y0, x1, y1 = x, y, x + w, y + h
    return (
        f"m {x0 + r} {y0} "
        f"l {x1 - r} {y0} "
        f"b {x1 - r + k} {y0} {x1} {y0 + r - k} {x1} {y0 + r} "
        f"l {x1} {y1 - r} "
        f"b {x1} {y1 - r + k} {x1 - r + k} {y1} {x1 - r} {y1} "
        f"l {x0 + r} {y1} "
        f"b {x0 + r - k} {y1} {x0} {y1 - r + k} {x0} {y1 - r} "
        f"l {x0} {y0 + r} "
        f"b {x0} {y0 + r - k} {x0 + r - k} {y0} {x0 + r} {y0}"
    )


def _measure_badge_width(text: str, font_size: int = 36) -> int:
    font_path = FONTS_DIR / "IBMPlexSansThai-Bold.ttf"
    if font_path.exists():
        font = ImageFont.truetype(str(font_path), font_size)
        return int(round(font.getlength(text)))
    return len(text) * 20


def _write_ass_overlay(timeline: list[dict[str, Any]], out_ass: Path, width: int = 1080, height: int = 1920) -> Path:
    """Generate ASS subtitle overlay using HarfBuzz Thai shaping (zero floating vowels, NO bottom subtitles)."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: BadgeBg,Arial,20,&H0024BFFB,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,0,3,7,0,0,0,1
Style: TimeBadge,IBM Plex Sans Thai,36,&H00121218,&H000000FF,&H0024BFFB,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,94,64,96,1
Style: Headline,Kanit,72,&H00FFFFFF,&H000000FF,&H00121218,&H95000000,-1,0,0,0,100,100,0,0,1,7,4,8,56,56,178,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for item in timeline:
        t0 = _format_ass_time(float(item["start"]))
        t1 = _format_ass_time(float(item["start"]) + float(item["clip_duration"]))
        raw_badge = str(item.get("time_badge", ""))
        badge = _escape_ass(raw_badge)
        headline = _wrap_thai_headline(_escape_ass(str(item.get("headline", ""))), max_chars=21)

        pill_w = max(220, min(width - 128, _measure_badge_width(raw_badge, 36) + 64))
        pill_draw = _ass_rounded_rect(64, 84, pill_w, 64, 32)

        lines.append(f"Dialogue: 0,{t0},{t1},BadgeBg,,0,0,0,,{{\\pos(0,0)\\p1}}{pill_draw}{{\\p0}}\n")
        lines.append(f"Dialogue: 1,{t0},{t1},TimeBadge,,0,0,0,,{badge}\n")
        lines.append(f"Dialogue: 2,{t0},{t1},Headline,,0,0,0,,{{\\fad(90,60)}}{headline}\n")

    out_ass.write_text("".join(lines), encoding="utf-8")
    return out_ass


def _camera_filter(motion: str, frames: int, fps: int, width: int, height: int) -> str:
    """Build smooth sub-pixel Ken Burns zoompan filter at target FPS."""
    # Upscale 2x before zoompan to eliminate integer rounding jitter
    up_w = width * 2
    denom = max(1, frames - 1)
    if motion == "zoom_out":
        z_expr = f"1.12-0.10*(on/{denom})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z_expr = "1.09"
        x_expr = f"(iw-iw/zoom)*(1-on/{denom})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = "1.09"
        x_expr = f"(iw-iw/zoom)*(on/{denom})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "punch_zoom":
        # Quick comedic punch-in then steady hold
        z_expr = f"min(1.16,1.02+0.14*min(1,on/{max(1, int(fps * 0.45))}))"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih*0.44-(ih/zoom/2)"
    else:  # zoom_in
        z_expr = f"1.02+0.10*(on/{denom})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    return (
        f"scale={up_w}:-1:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps},"
        f"setsar=1"
    )


def render_final_video(
    timeline_data: dict[str, Any],
    scene_images: dict[str, Path],
    audio_mix_wav: Path,
    out_dir: Path,
    width: int = 1080,
    height: int = 1920,
) -> tuple[Path, Path]:
    """Deterministically render all animated panels + Thai HarfBuzz top header + audio mix -> final MP4."""
    ffmpeg = _ffmpeg_bin()
    fps = int(timeline_data["fps"])
    timeline = timeline_data["timeline"]

    clips_dir = out_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # 1. Render each animated panel clip
    clip_paths: list[Path] = []
    for item in timeline:
        sid = item["id"]
        dur = float(item["clip_duration"])
        frames = max(1, int(round(dur * fps)))
        img_path = scene_images[sid]
        clip_out = clips_dir / f"{sid}.mp4"

        vf = _camera_filter(item.get("camera_motion", "zoom_in"), frames, fps, width, height)
        cmd = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-i",
            str(img_path),
            "-vf",
            vf,
            "-t",
            f"{dur:.3f}",
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(clip_out),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clip_paths.append(clip_out)

    # 2. Build concat manifest + top scrim PNG + HarfBuzz ASS overlay
    concat_txt = clips_dir / "concat.txt"
    concat_txt.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\n" for p in clip_paths),
        encoding="utf-8",
    )

    overlay_png = _build_top_overlay_png(out_dir / "top_overlay.png", width=width, height=height)
    # Keep ASS virtual PlayRes at 1080x1920 so libass scales typography identically on 720x1280 and 1080x1920
    overlay_ass = _write_ass_overlay(timeline, out_dir / "overlay.ass", width=1080, height=1920)

    slug = timeline_data.get("episode_slug", "episode")
    final_mp4 = out_dir / f"p3go_{slug}_{height}p_{fps}fps.mp4"

    # Escape path separators/colons for FFmpeg ass filter
    ass_escaped = str(overlay_ass.resolve()).replace("\\", "/").replace(":", "\\:")
    fonts_escaped = str(FONTS_DIR.resolve()).replace("\\", "/").replace(":", "\\:")

    filter_complex = (
        f"[0:v][1:v]overlay=0:0:shortest=1,"
        f"ass='{ass_escaped}':fontsdir='{fonts_escaped}'[vout]"
    )

    final_cmd = [
        ffmpeg,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_txt),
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
        "17",
        "-maxrate",
        "9M",
        "-bufsize",
        "18M",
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
    subprocess.run(final_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 3. Extract a crisp preview PNG frame (~1.2s in) for quick visual inspection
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

    return final_mp4, preview_png
