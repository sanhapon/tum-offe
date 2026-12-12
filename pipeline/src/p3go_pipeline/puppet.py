"""Zero-cost Free Mode Comic-Panel Webtoon Compositor (0.00 THB/video).

Composes crisp multi-panel 9:16 Korean-Thai webtoon scenes from the 22 cropped
Master Character expression sprites + themed backdrops + procedural comic FX
(halftone dots, manga speedlines, sparkle bursts, notification icon badges).
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .schemas import SceneSpec

SPRITES_DIR = Path(__file__).resolve().parents[2] / "assets" / "sprites"
BACKGROUNDS_DIR = Path(__file__).resolve().parents[2] / "assets" / "backgrounds"

# Themed 2D webtoon backdrop gradients (top_rgb, bottom_rgb, accent_rgb)
BACKDROP_THEMES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]] = {
    "morning": ((35, 58, 102), (242, 198, 152), (251, 191, 36)),
    "noon": ((24, 62, 112), (125, 196, 232), (56, 189, 248)),
    "afternoon": ((42, 52, 94), (246, 184, 134), (251, 146, 60)),
    "evening": ((38, 24, 68), (190, 96, 118), (244, 114, 182)),
    "night": ((14, 18, 38), (38, 48, 86), (129, 140, 248)),
    "shock": ((34, 10, 22), (122, 18, 42), (248, 113, 113)),
}


def _infer_mood(scene: SceneSpec) -> str:
    text = f"{scene.headline} {' '.join(d.text for d in scene.dialogues)} {scene.visual_prompt}".lower()
    if scene.sfx in ("sparkle_shock", "dramatic_boom", "record_scratch") or any(
        k in text for k in ("ช็อก", "โป๊ะ", "ป่วยจริง", "horror", "panic", "อ้าว", "ตื่นตระหนก", "ไข้ขึ้น")
    ):
        return "shock"
    if any(k in text for k in ("โกรธ", "หงุดหงิด", "มองแรง", "angry", "scowl", "ซ้ำเติม", "ดุ")):
        return "angry"
    if scene.sfx in ("pop_cool", "swoosh_zoom") or any(
        k in text for k in ("หล่อ", "ยิ้ม", "สบายใจ", "คาเฟ่", "เซลฟี่", "confident", "happy", "smile", "ออสการ์")
    ):
        return "happy"
    return "neutral"


def _pick_sprite(character_id: str, mood: str, is_secondary: bool = False) -> Path | None:
    char_dir = SPRITES_DIR / character_id
    if not char_dir.exists():
        char_dir = SPRITES_DIR / "tum"

    if character_id == "thungngoen":
        order = ["side_eye", "neutral", "profile", "back"] if is_secondary or mood in ("shock", "angry") else ["neutral", "side_eye"]
    elif character_id == "boss":
        if mood == "shock":
            # Deadpan smug/cold smile or stern glare when busting Tum!
            order = ["angry", "happy", "three_quarter", "neutral"]
        elif mood == "angry":
            order = ["angry", "neutral", "three_quarter"]
        elif mood == "happy":
            order = ["happy", "three_quarter", "neutral"]
        else:
            order = ["three_quarter", "neutral", "angry"]
    else:
        if mood == "shock":
            order = ["shock", "angry", "neutral"]
        elif mood == "angry":
            order = ["angry", "shock", "three_quarter"]
        elif mood == "happy":
            order = ["happy", "three_quarter", "neutral"]
        else:
            order = ["three_quarter", "neutral", "happy"]

    for name in order:
        cand = char_dir / f"{name}.webp"
        if cand.exists():
            return cand
    any_files = sorted(char_dir.glob("*.webp"))
    return any_files[0] if any_files else None


def _draw_backdrop(width: int, height: int, theme_key: str, mood: str) -> Image.Image:
    # Optional drop-in custom background image if present in pipeline/assets/backgrounds/
    custom_bg = BACKGROUNDS_DIR / f"{theme_key}.png"
    if custom_bg.exists():
        return ImageOps.fit(Image.open(custom_bg).convert("RGB"), (width, height), Image.Resampling.LANCZOS)

    top_c, bot_c, accent_c = BACKDROP_THEMES.get(
        "shock" if mood == "shock" else theme_key,
        BACKDROP_THEMES["afternoon"],
    )

    bg = Image.new("RGBA", (width, height), (*top_c, 255))
    draw = ImageDraw.Draw(bg)

    # Smooth vertical gradient
    for y in range(height):
        t = y / float(max(1, height - 1))
        r = int(top_c[0] + (bot_c[0] - top_c[0]) * t)
        g = int(top_c[1] + (bot_c[1] - top_c[1]) * t)
        b = int(top_c[2] + (bot_c[2] - top_c[2]) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    # Subtle comic halftone dots across backdrop
    dot_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dot_layer)
    step = max(24, width // 30)
    for y in range(step // 2, height, step):
        offset = (step // 2) if ((y // step) % 2 == 1) else 0
        for x in range(offset, width, step):
            rad = max(2, width // 280)
            dd.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 255, 255, 18))
    bg = Image.alpha_composite(bg, dot_layer)

    # Radial manga speedlines for high-energy / shock / happy scenes
    if mood in ("shock", "angry", "happy"):
        lines_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lines_layer)
        cx, cy = width // 2, int(height * 0.54)
        num_rays = 44 if mood == "shock" else 28
        ray_color = (*accent_c, 68 if mood == "shock" else 42)
        outer_r = int(math.hypot(width, height) * 0.72)
        inner_r = int(width * (0.28 if mood == "shock" else 0.38))
        for i in range(num_rays):
            ang = (2 * math.pi * i) / num_rays
            spread = 0.022 if mood == "shock" else 0.015
            p1 = (cx + int(math.cos(ang) * inner_r), cy + int(math.sin(ang) * inner_r))
            p2 = (cx + int(math.cos(ang - spread) * outer_r), cy + int(math.sin(ang - spread) * outer_r))
            p3 = (cx + int(math.cos(ang + spread) * outer_r), cy + int(math.sin(ang + spread) * outer_r))
            ld.polygon([p1, p2, p3], fill=ray_color)
        bg = Image.alpha_composite(bg, lines_layer)

    return bg


def _make_comic_card(
    sprite_path: Path,
    card_w: int,
    card_h: int,
    border_px: int = 10,
    radius: int = 28,
    accent_ring: tuple[int, int, int] | None = None,
) -> Image.Image:
    """Frame a character expression panel as a crisp webtoon card with shadow and bold ink border."""
    pad = 24
    canvas = Image.new("RGBA", (card_w + pad * 2, card_h + pad * 2), (0, 0, 0, 0))

    # Drop shadow
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [(pad + 6, pad + 12), (pad + card_w + 6, pad + card_h + 12)],
        radius=radius,
        fill=(0, 0, 0, 140),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=10))
    canvas = Image.alpha_composite(canvas, shadow)

    # Outer white comic border + optional accent ring
    bd = ImageDraw.Draw(canvas)
    outer_fill = (*accent_ring, 255) if accent_ring else (255, 255, 255, 255)
    bd.rounded_rectangle(
        [(pad, pad), (pad + card_w, pad + card_h)],
        radius=radius,
        fill=outer_fill,
        outline=(18, 18, 24, 255),
        width=max(3, border_px // 3),
    )

    # Inner rounded panel artwork
    inner_w = card_w - border_px * 2
    inner_h = card_h - border_px * 2
    art = ImageOps.fit(
        Image.open(sprite_path).convert("RGBA"),
        (inner_w, inner_h),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.28),
    )

    mask = Image.new("L", (inner_w, inner_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [(0, 0), (inner_w, inner_h)],
        radius=max(8, radius - border_px),
        fill=255,
    )
    canvas.paste(art, (pad + border_px, pad + border_px), mask)

    return canvas


def _draw_comic_fx(canvas: Image.Image, scene: SceneSpec, mood: str) -> Image.Image:
    """Add crisp vector comic accents (sparkles / shock burst / notification bell — zero garbled text)."""
    w, h = canvas.size
    fx = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(fx)

    if mood == "happy" or scene.sfx == "pop_cool":
        # Four-point golden comic sparkles around main panel
        for sx, sy, sr in [(int(w * 0.14), int(h * 0.30), 22), (int(w * 0.87), int(h * 0.34), 28), (int(w * 0.84), int(h * 0.72), 18)]:
            pts = [
                (sx, sy - sr),
                (sx + sr // 4, sy - sr // 4),
                (sx + sr, sy),
                (sx + sr // 4, sy + sr // 4),
                (sx, sy + sr),
                (sx - sr // 4, sy + sr // 4),
                (sx - sr, sy),
                (sx - sr // 4, sy - sr // 4),
            ]
            d.polygon(pts, fill=(254, 240, 138, 235), outline=(18, 18, 24, 220))

    if scene.sfx in ("notification_ping", "phone_ring"):
        # Crisp floating green/red notification ping badge on top-right of comic panel
        bx, by, br = int(w * 0.84), int(h * 0.27), max(28, w // 24)
        d.ellipse((bx - br, by - br, bx + br, by + br), fill=(239, 68, 68, 245), outline=(255, 255, 255, 255), width=4)
        # Exclamation mark icon inside notification badge
        d.rounded_rectangle((bx - 5, by - br // 2 + 4, bx + 5, by + 4), radius=4, fill=(255, 255, 255, 255))
        d.ellipse((bx - 5, by + 10, bx + 5, by + 20), fill=(255, 255, 255, 255))

    return Image.alpha_composite(canvas, fx)


def compose_free_scene_image(
    scene: SceneSpec,
    out_path: Path,
    width: int = 720,
    height: int = 1280,
) -> Path:
    """Compose a zero-cost 9:16 multi-panel webtoon image for `--mode free`."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mood = _infer_mood(scene)
    canvas = _draw_backdrop(width, height, scene.time_of_day, mood)

    chars = [c for c in scene.characters if c != "narrator"] or ["tum"]
    primary_char = chars[0]
    secondary_char = chars[1] if len(chars) > 1 else None

    primary_sprite = _pick_sprite(primary_char, mood, is_secondary=False)
    secondary_sprite = _pick_sprite(secondary_char, mood, is_secondary=True) if secondary_char else None

    border_px = max(8, width // 85)
    radius = max(20, width // 30)

    if primary_sprite and not secondary_sprite:
        # Single hero panel layout (cleanly centered between top headline & bottom TikTok safe zone)
        card_w = int(width * 0.86)
        card_h = int(height * 0.56)
        card = _make_comic_card(
            primary_sprite,
            card_w,
            card_h,
            border_px=border_px,
            radius=radius,
            accent_ring=(251, 191, 36) if mood == "happy" else ((248, 113, 113) if mood == "shock" else None),
        )
        px = (width - card.width) // 2
        py = int(height * 0.24)
        canvas = Image.alpha_composite(canvas, _place_on_canvas(canvas.size, card, px, py))
    elif primary_sprite and secondary_sprite:
        # 2-Character Dynamic Split + Pop-out Reaction Inset layout!
        main_w = int(width * 0.84)
        main_h = int(height * 0.43)
        main_card = _make_comic_card(
            primary_sprite,
            main_w,
            main_h,
            border_px=border_px,
            radius=radius,
            accent_ring=(248, 113, 113) if mood == "shock" else None,
        )
        mx = int(width * 0.05) - 12
        my = int(height * 0.22)
        canvas = Image.alpha_composite(canvas, _place_on_canvas(canvas.size, main_card, mx, my))

        # Reaction inset panel (slightly tilted for authentic webtoon punch!)
        sub_w = int(width * 0.50)
        sub_h = int(height * 0.26)
        sub_card = _make_comic_card(
            secondary_sprite,
            sub_w,
            sub_h,
            border_px=max(7, border_px - 1),
            radius=max(16, radius - 4),
            accent_ring=(251, 191, 36),
        ).rotate(-3.2, resample=Image.Resampling.BICUBIC, expand=True)

        sx = width - sub_card.width - int(width * 0.04)
        sy = int(height * 0.58)
        canvas = Image.alpha_composite(canvas, _place_on_canvas(canvas.size, sub_card, sx, sy))

    canvas = _draw_comic_fx(canvas, scene, mood)
    canvas.convert("RGB").save(out_path, format="PNG")
    return out_path


def _place_on_canvas(size: tuple[int, int], overlay: Image.Image, x: int, y: int) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    layer.paste(overlay, (x, y), overlay)
    return layer
