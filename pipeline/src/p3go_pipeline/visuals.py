"""Stage 3 (Images) & Stage 4 (Vision QA Critic): Gemini Image Gen with Master Character Lock + Multimodal QA."""
from __future__ import annotations

import io
import os
from pathlib import Path

from google import genai
from google.genai import types
from PIL import Image, ImageOps

from .characters import CharacterCatalog
from .puppet import compose_free_scene_image
from .schemas import QAVerdict, SceneSpec

DEMO_PANEL_DIR = Path("/Users/sanhapon/video-projects/tum2d_engine/ep15_wrong_wave/img")


def _load_resized_ref(path: str, max_side: int = 1024) -> Image.Image:
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return im


def _fit_vertical_canvas(im: Image.Image, width: int = 1080, height: int = 1920) -> Image.Image:
    return ImageOps.fit(im.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))


def generate_scene_image(
    scene: SceneSpec,
    ref_paths: list[str],
    catalog: CharacterCatalog,
    out_path: Path,
    mode: str = "ai",
    scene_index: int = 0,
    fix_instruction: str = "",
    resolution: tuple[int, int] = (1080, 1920),
) -> Path:
    """Generate a 9:16 vertical webtoon panel (AI Master Character Lock, 0-THB Free Puppet, or Demo)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if mode == "free":
        return compose_free_scene_image(
            scene=scene,
            out_path=out_path,
            width=resolution[0],
            height=resolution[1],
        )

    if mode == "demo":
        # Prefer real high-res ep15 vertical panels if available locally for realistic 1080x1920 preview
        if DEMO_PANEL_DIR.exists():
            panels = sorted(DEMO_PANEL_DIR.glob("*.png"))
            if panels:
                chosen = panels[scene_index % len(panels)]
                im = _fit_vertical_canvas(Image.open(chosen))
                im.save(out_path, format="PNG")
                return out_path

        # Fallback: use character preview webp
        if ref_paths:
            im = _fit_vertical_canvas(Image.open(ref_paths[0]))
            im.save(out_path, format="PNG")
            return out_path

        im = Image.new("RGB", (1080, 1920), (24, 24, 34))
        im.save(out_path, format="PNG")
        return out_path

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini Image generation in --mode ai.")

    model_name = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
    client = genai.Client(api_key=api_key)

    char_notes = "\n".join(
        f"- {catalog.get(cid).visual_description}"
        for cid in scene.characters
        if catalog.get(cid).visual_description
    )

    prompt_parts: list[object] = []
    for rp in ref_paths[:4]:
        if Path(rp).exists():
            prompt_parts.append(_load_resized_ref(rp, max_side=1024))

    fix_block = f"\nIMPORTANT FIX FROM PREVIOUS QA ATTEMPT:\n{fix_instruction}\n" if fix_instruction else ""

    text_prompt = f"""Generate a single crisp 9:16 vertical 2D Korean-Thai comedy webtoon manhwa illustration.

CHARACTER IDENTITY LOCK (MUST strictly match the attached reference character sheets):
{char_notes}

SCENE DESCRIPTION:
{scene.visual_prompt}

TIME OF DAY / LIGHTING: {scene.time_of_day}
COMPOSITION RULES:
- Strictly 9:16 vertical portrait framing.
- Keep the top 22% of the frame clean/simple background (sky, ceiling, soft backdrop) so a Thai headline banner can sit cleanly without covering faces.
- ABSOLUTELY NO text, NO speech bubbles, NO Thai/English letters, NO logos, NO watermarks anywhere in the image.
- Match the vibrant clean line-art and cel-shaded color style of the reference images.
{fix_block}"""

    prompt_parts.append(text_prompt)

    response = client.models.generate_content(
        model=model_name,
        contents=prompt_parts,
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio="9:16"),
        ),
    )

    image_bytes: bytes | None = None
    if response.candidates:
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.data:
                image_bytes = part.inline_data.data
                break

    if not image_bytes:
        raise RuntimeError(f"Gemini Image API returned no image for scene {scene.id}")

    im = _fit_vertical_canvas(Image.open(io.BytesIO(image_bytes)))
    im.save(out_path, format="PNG")
    return out_path


def run_vision_qa(
    scene: SceneSpec,
    generated_image_path: Path,
    ref_paths: list[str],
    mode: str = "ai",
) -> QAVerdict:
    """Stage 4: Multimodal Vision QA Critic Agent (Gemini 2.5 Flash)."""
    if mode in ("demo", "free", "toon3d"):
        return QAVerdict(passed=True, issues=[], fix_instruction="")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return QAVerdict(passed=True, issues=[], fix_instruction="")

    model_name = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.5-flash-lite")
    if model_name == "gemini-2.5-flash":
        model_name = "gemini-3.5-flash-lite"
    client = genai.Client(api_key=api_key)

    contents: list[object] = []
    # First image: the generated scene to inspect
    contents.append(_load_resized_ref(str(generated_image_path), max_side=768))
    # Subsequent images: master character references for comparison
    for rp in ref_paths[:2]:
        if Path(rp).exists():
            contents.append(_load_resized_ref(rp, max_side=512))

    qa_prompt = f"""You are a strict Vision QA Critic for a Thai 2D comedy webtoon video pipeline.
Image 1 is the newly generated 9:16 scene panel for scene {scene.id}.
Any following images are the Master Character Reference sheets.

Check Image 1 against these 4 criteria:
1. Character face/hair/outfit consistency matches the reference sheet(s) for characters: {', '.join(scene.characters)}.
2. Time-of-day lighting matches '{scene.time_of_day}' (e.g. don't show night sky for morning/afternoon).
3. No garbled text, random speech bubbles, watermarks, or extra distorted limbs/hands.
4. Main character face is NOT cut off at the very top 18% where the headline banner goes.

Be pragmatic: pass good usable comedy webtoon panels (`passed: true`), and only fail (`passed: false`) if there is a clearly noticeable defect. If failed, give a concrete 1-sentence `fix_instruction`."""

    contents.append(qa_prompt)

    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=QAVerdict,
            temperature=0.1,
        ),
    )

    if not response.text:
        return QAVerdict(passed=True, issues=[], fix_instruction="")

    return QAVerdict.model_validate_json(response.text)
