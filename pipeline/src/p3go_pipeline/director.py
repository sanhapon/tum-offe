"""Stage 1: Story & Hook Director Agent (Groq or Gemini 2.5 Flash structured JSON output)."""
from __future__ import annotations

import json
import os
import re
import httpx
from google import genai
from google.genai import types

from .schemas import DialogueLine, SceneSpec, StoryPlan

DIRECTOR_SYSTEM_PROMPT = """You are an elite Thai vertical comedy/storytelling short-video (9:16 TikTok/Reels/Shorts) director.

STRICT RULES:
1. Respect the user's plot and character names! If the user names a protagonist (e.g. "ชัย", "สมชาย", "น้องมิ้น"), write the story about THAT character. Only use "ตั้ม" if the user mentions "ตั้ม" or leaves the protagonist unnamed. Whenever "ตั้ม" is used, ALWAYS write "ตั้ม" — NEVER "ไอ้ตั้ม".
2. Map characters to our 4 actor/voice IDs in `characters` and `dialogues[].speaker`:
   - tum: main young male lead / protagonist (e.g. ชัย, ตั้ม, ชายหนุ่ม).
   - prae: young female character / friend / coworker (e.g. น้องแพร, แฟนคลับ, เพื่อนหญิง).
   - boss: older/serious male character / creditor / boss / authority figure.
   - thungngoen: sarcastic cat / comedic sidekick commentator.
3. Episode pacing & Thai quality:
   - Output 5 scenes (b01..b05) targeting ~22–28 seconds total spoken duration.
   - Scene b01 MUST hook in the first 2 seconds with a punchy relatable twist.
   - CRITICAL THAI QUALITY: Every Thai headline and dialogue MUST be 100% natural, grammatically correct, typo-free modern spoken Thai. Double-check every Thai character name against the user's prompt (e.g. if the prompt says "ชัย", NEVER misspell it as "เชฟ"). Do NOT invent nonsense Thai words.
   - Final scene (b05) ends with a memorable punchline + short engaging Thai question to spark TikTok comments.
4. Explicit visual direction per scene:
   - Set `setting` (`bedroom` / `mall` / `office`), `mood` (`happy` / `neutral` / `shock` / `angry` / `deadpan`), and `pose` (`selfie` / `phone_text` / `coffee_strut` / `panic` / `idle`) to match the exact emotion of that beat!
   - `headline` is placed in the TOP banner (max 34 Thai chars, punchy, NO quotes).
   - `time_badge` is a crisp top-left pill like "14:00 น. · ห้างหรู" or "22:30 น. · ห้องเช่า".
   - `visual_prompt` MUST be in detailed English, describing a 9:16 vertical comedy illustration, keeping the top 22% clean/uncluttered for the Thai headline banner, and forbidding text inside the image.
5. SFX: Pick ONLY from the allowed `sfx` enum values (`sparkle_shock`, `slap_punch`, `pop_cool`, `phone_ring`, `elevator_ding`, `record_scratch`, `swoosh_zoom`, `awkward_chime`, `dramatic_boom`, `notification_ping`).
"""


def _sanitize_tum_naming(plan: StoryPlan) -> StoryPlan:
    """Hard guardrail: ensure 'ไอ้ตั้ม' never slips through anywhere."""
    plan.title_th = plan.title_th.replace("ไอ้ตั้ม", "ตั้ม")
    plan.hook_summary = plan.hook_summary.replace("ไอ้ตั้ม", "ตั้ม")
    for scene in plan.scenes:
        scene.headline = scene.headline.replace("ไอ้ตั้ม", "ตั้ม")
        scene.time_badge = scene.time_badge.replace("ไอ้ตั้ม", "ตั้ม")
        for line in scene.dialogues:
            line.text = line.text.replace("ไอ้ตั้ม", "ตั้ม")
    plan.episode_slug = re.sub(r"[^a-z0-9_]+", "_", plan.episode_slug.lower()).strip("_") or "episode"
    return plan


def build_demo_story(user_prompt: str) -> StoryPlan:
    """Offline zero-cost deterministic story plan for `--mode demo` testing."""
    short_hook = user_prompt.strip().replace("ไอ้ตั้ม", "ตั้ม")
    is_sick_mall = "ป่วย" in short_hook and ("ห้าง" in short_hook or "เจ้านาย" in short_hook)

    if is_sick_mall:
        return StoryPlan(
            episode_slug="demo_fake_sick_mall",
            title_th="ลาป่วยเดินห้าง เจ้านายมากดไลก์!",
            hook_summary="ตั้มแกล้งไลน์ลาป่วยแต่ดันเผลอโพสต์รูปเดินห้าง แล้วเจ้านายมากดไลก์พร้อมคอมเมนต์",
            scenes=[
                SceneSpec(
                    id="b01",
                    time_badge="08:15 น. · ห้องนอน",
                    headline="แกล้งไลน์ลาป่วย เนียนระดับออสการ์!",
                    dialogues=[
                        DialogueLine(
                            speaker="tum",
                            text="เช้านี้ขี้เกียจไปทำงานสุดๆ! เลยพิมพ์ไลน์บอกบอสว่า ป่วยหนัก ลุกไม่ไหวเลยครับ!",
                        )
                    ],
                    characters=["tum", "thungngoen"],
                    visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon manhwa illustration of Tum lying smugly in bed texting on smartphone while chubby orange tabby cat Thungngoen gives him an unimpressed deadpan side-eye, bright morning bedroom sunlight, clean uncluttered upper 22% area, no text or speech bubbles.",
                    time_of_day="morning",
                    setting="bedroom",
                    mood="happy",
                    pose="phone_text",
                    sfx="notification_ping",
                    camera_motion="zoom_in",
                    pause_after_sec=0.38,
                ),
                SceneSpec(
                    id="b02",
                    time_badge="14:20 น. · ห้างดัง",
                    headline="บ่ายปุ๊บ หายป่วยทันที! เดินห้างฉ่ำ",
                    dialogues=[
                        DialogueLine(
                            speaker="tum",
                            text="พอตกบ่ายอาการดีขึ้นแบบปาฏิหาริย์! แต่งตัวหล่อจัดเต็ม ออกมาเดินตากแอร์ในห้างสบายใจ!",
                        )
                    ],
                    characters=["tum"],
                    visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon manhwa illustration of Tum dressed sharply holding iced coffee strutting confidently through a bright luxury Bangkok shopping mall, sparkles around him, afternoon indoor daylight, clean uncluttered upper 22%, no text.",
                    time_of_day="afternoon",
                    setting="mall",
                    mood="happy",
                    pose="coffee_strut",
                    sfx="pop_cool",
                    camera_motion="pan_right",
                    pause_after_sec=0.38,
                ),
                SceneSpec(
                    id="b03",
                    time_badge="14:35 น. · คาเฟ่ในห้าง",
                    headline="ความหล่อมันบังตา เผลอโพสต์ลงโซเชียล!",
                    dialogues=[
                        DialogueLine(
                            speaker="tum",
                            text="เห็นมุมถ่ายรูปสวยจัด เลยลืมตัว! กดเซลฟี่หล่อๆ โพสต์ลงโซเชียลไปหนึ่งกรุบ!",
                        )
                    ],
                    characters=["tum"],
                    visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon manhwa illustration of Tum striking a handsome selfie pose at a trendy mall cafe holding up his smartphone with proud smile, warm cafe lighting, clean uncluttered upper 22%, no text.",
                    time_of_day="afternoon",
                    setting="mall",
                    mood="happy",
                    pose="selfie",
                    sfx="swoosh_zoom",
                    camera_motion="zoom_out",
                    pause_after_sec=0.36,
                ),
                SceneSpec(
                    id="b04",
                    time_badge="14:36 น. · เด้งปุ๊บช็อกปั๊บ!",
                    headline="บอสมากดไลก์ พร้อมเมนต์สุดช็อก!!",
                    dialogues=[
                        DialogueLine(
                            speaker="tum",
                            text="โพสต์ไปไม่ถึงนาที แจ้งเตือนเด้งรัวๆ... บอสมากดไลก์แถมคอมเมนต์ว่า",
                        ),
                        DialogueLine(
                            speaker="boss",
                            text="ตั้ม... ห้างนี้แอร์เย็นดีนะ หายป่วยไวๆ เดี๋ยวพรุ่งนี้คุยกัน",
                        ),
                    ],
                    characters=["tum", "boss"],
                    visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon manhwa split dramatic comedy shot: Tum freezing in pale comic horror staring at his glowing phone while deadpan Boss in charcoal suit smiles coldly in background overlay, dramatic shock lines, clean upper 22%, no text.",
                    time_of_day="afternoon",
                    setting="mall",
                    mood="shock",
                    pose="panic",
                    sfx="sparkle_shock",
                    camera_motion="punch_zoom",
                    pause_after_sec=0.42,
                ),
                SceneSpec(
                    id="b05",
                    time_badge="14:37 น. · ป่วยจริงแล้ว!",
                    headline="จังหวะนี้แทบจะป่วยจริงกลางห้าง!!",
                    dialogues=[
                        DialogueLine(
                            speaker="tum",
                            text="จังหวะนั้นไข้ขึ้นของจริงเลยครับ! ใครเคยลาป่วยแล้วโป๊ะแตกแบบนี้บ้าง? เมนต์เล่าหน่อย!",
                        )
                    ],
                    characters=["tum", "thungngoen"],
                    visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon manhwa illustration of Tum clutching his chest dramatically sweating bullets in comedic panic in the mall while chubby orange cat Thungngoen appears in a funny deadpan reaction vignette, clean upper 22%, no text.",
                    time_of_day="afternoon",
                    setting="mall",
                    mood="shock",
                    pose="panic",
                    sfx="dramatic_boom",
                    camera_motion="zoom_in",
                    pause_after_sec=0.40,
                ),
            ],
        )

    return StoryPlan(
        episode_slug="demo_tum_office",
        title_th=short_hook[:32] or "ชีวิตออฟฟิศของตั้ม",
        hook_summary=short_hook,
        scenes=[
            SceneSpec(
                id="b01",
                time_badge="09:00 น. · ออฟฟิศ",
                headline=short_hook[:30] or "เปิดเรื่องก็ปั่นแล้ว!",
                dialogues=[
                    DialogueLine(speaker="tum", text=f"เรื่องมันเริ่มจาก {short_hook[:70]} ครับ!")
                ],
                characters=["tum"],
                visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon illustration of Tum at a bright Bangkok office desk looking surprised, clean upper 22%, no text.",
                time_of_day="morning",
                sfx="sparkle_shock",
                camera_motion="zoom_in",
            ),
            SceneSpec(
                id="b02",
                time_badge="09:05 น. · โต๊ะทำงาน",
                headline="น้องแพรยังแอบมองแรง!",
                dialogues=[
                    DialogueLine(speaker="prae", text="พี่ตั้มคะ... รอบนี้มั่นใจจริงๆ เหรอคะ?"),
                    DialogueLine(speaker="tum", text="มั่นใจเกินร้อยครับน้องแพร!"),
                ],
                characters=["tum", "prae"],
                visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon illustration of polite female coworker Prae with round gold glasses looking worried at overly confident Tum, clean upper 22%, no text.",
                time_of_day="morning",
                sfx="pop_cool",
                camera_motion="pan_left",
            ),
            SceneSpec(
                id="b03",
                time_badge="12:30 น. · จุดพีค!",
                headline="ยังไม่ทันขาดคำ... โป๊ะแตกทันที!",
                dialogues=[
                    DialogueLine(speaker="boss", text="ตั้ม... เดี๋ยวเข้าห้องประชุมมาคุยกับผมหน่อยนะ"),
                ],
                characters=["tum", "boss"],
                visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon illustration of deadpan Boss in charcoal suit appearing behind panicked Tum, dramatic comedy lighting, clean upper 22%, no text.",
                time_of_day="noon",
                sfx="dramatic_boom",
                camera_motion="punch_zoom",
            ),
            SceneSpec(
                id="b04",
                time_badge="18:00 น. · คอนโด",
                headline="กลับบ้านมาเจ้าถุงเงินยังซ้ำเติม!",
                dialogues=[
                    DialogueLine(
                        speaker="tum",
                        text="วันนี้อยากลาออกวันละสามรอบเลยครับ! เคยเจอเหตุการณ์พีคๆ แบบนี้ไหม เมนต์บอกหน่อย!",
                    )
                ],
                characters=["tum", "thungngoen"],
                visual_prompt="Vertical 9:16 Korean-Thai comedy webtoon illustration of exhausted Tum slumped on sofa while chubby orange tabby cat Thungngoen gives deadpan side-eye, warm evening glow, clean upper 22%, no text.",
                time_of_day="evening",
                sfx="elevator_ding",
                camera_motion="zoom_out",
            ),
        ],
    )


DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
FALLBACK_GROQ_MODEL = "openai/gpt-oss-120b"

COMPACT_JSON_SPEC = """Return ONLY valid JSON with this exact structure (5 scenes, b01..b05):
{
  "episode_slug": "ascii_snake_case",
  "title_th": "ชื่อตอนภาษาไทยสั้นๆ",
  "hook_summary": "สรุปพล็อต 1 ประโยค",
  "scenes": [
    {
      "id": "b01",
      "time_badge": "14:00 น. · ห้างหรู",
      "headline": "พาดหัวไทยสั้นๆ ไม่เกิน 32 ตัวอักษร",
      "dialogues": [{"speaker": "tum", "text": "บทพากย์ภาษาไทยธรรมชาติ"}],
      "characters": ["tum"],
      "visual_prompt": "Short English 9:16 comedy illustration prompt",
      "time_of_day": "afternoon",
      "setting": "mall",
      "mood": "happy",
      "pose": "selfie",
      "sfx": "pop_cool",
      "camera_motion": "zoom_in",
      "pause_after_sec": 0.38
    }
  ]
}"""


def _call_groq_once(user_prompt: str, api_key: str, model_name: str) -> httpx.Response:
    system_msg = f"{DIRECTOR_SYSTEM_PROMPT}\n\n{COMPACT_JSON_SPEC}"
    body: dict[str, object] = {
        "model": model_name,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_msg},
            {
                "role": "user",
                "content": f"สร้างสคริปต์ 5 ฉากภาษาไทยที่ถูกต้องเป็นธรรมชาติ ไม่มีคำสะกดผิด จากพล็อตนี้:\n{user_prompt}",
            },
        ],
    }
    if "qwen" in model_name:
        # Stay safely inside Groq free-tier 1,000 OTPM cap & disable verbose thinking tokens
        body["max_completion_tokens"] = 900
        body["reasoning_effort"] = "none"

    return httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=body,
        timeout=45.0,
    )


def _generate_with_groq(user_prompt: str, api_key: str) -> tuple[StoryPlan, str]:
    model_name = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    if model_name == "llama-3.3-70b-versatile":
        model_name = DEFAULT_GROQ_MODEL

    resp = _call_groq_once(user_prompt, api_key, model_name)
    if resp.status_code in (400, 429) and model_name != FALLBACK_GROQ_MODEL:
        model_name = FALLBACK_GROQ_MODEL
        resp = _call_groq_once(user_prompt, api_key, model_name)

    if resp.status_code >= 400:
        raise RuntimeError(f"Groq API error ({resp.status_code}): {resp.text[:300]}")

    payload = resp.json()
    content = payload["choices"][0]["message"]["content"]
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.DOTALL).strip()

    plan = StoryPlan.model_validate_json(content)
    return _sanitize_tum_naming(plan), f"groq:{model_name}"


DEFAULT_GEMINI_TEXT_MODEL = "gemini-3.5-flash-lite"


def _generate_with_gemini(user_prompt: str, api_key: str) -> tuple[StoryPlan, str]:
    model_name = os.getenv("GEMINI_TEXT_MODEL", DEFAULT_GEMINI_TEXT_MODEL).strip() or DEFAULT_GEMINI_TEXT_MODEL
    if model_name == "gemini-2.5-flash":
        model_name = DEFAULT_GEMINI_TEXT_MODEL
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=model_name,
        contents=f"สร้างสคริปต์ 5 ฉากภาษาไทยที่เป็นธรรมชาติและฮาแบบครีเอเตอร์ TikTok จากพล็อตนี้:\n\n{user_prompt}",
        config=types.GenerateContentConfig(
            system_instruction=DIRECTOR_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=StoryPlan,
            temperature=0.85,
        ),
    )

    if not response.text:
        raise RuntimeError("Director Agent (Gemini) returned an empty response.")

    plan = StoryPlan.model_validate_json(response.text)
    return _sanitize_tum_naming(plan), f"gemini:{model_name}"


def generate_story_plan(
    user_prompt: str,
    mode: str = "ai",
    llm_provider: str = "auto",
) -> tuple[StoryPlan, str]:
    """Return (StoryPlan, provider_used_label)."""
    if mode == "demo":
        return _sanitize_tum_naming(build_demo_story(user_prompt)), "demo-offline"

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if llm_provider == "groq":
        if not groq_key:
            raise RuntimeError("GROQ_API_KEY is not set in pipeline/.env (or environment).")
        return _generate_with_groq(user_prompt, groq_key)

    if llm_provider == "gemini":
        if not gemini_key:
            raise RuntimeError("GEMINI_API_KEY is not set in pipeline/.env (or environment).")
        return _generate_with_gemini(user_prompt, gemini_key)

    # llm_provider == "auto": prefer Gemini if GEMINI_API_KEY is set (best Thai quality), else Groq, else demo
    if mode in ("free", "toon3d"):
        if gemini_key:
            return _generate_with_gemini(user_prompt, gemini_key)
        if groq_key:
            return _generate_with_groq(user_prompt, groq_key)
        return _sanitize_tum_naming(build_demo_story(user_prompt)), "demo-fallback"

    # mode == "ai"
    if gemini_key:
        return _generate_with_gemini(user_prompt, gemini_key)
    if groq_key:
        return _generate_with_groq(user_prompt, groq_key)
    raise RuntimeError(
        "Neither GEMINI_API_KEY nor GROQ_API_KEY is set. Put one in pipeline/.env or run with --mode toon3d / --mode free."
    )
