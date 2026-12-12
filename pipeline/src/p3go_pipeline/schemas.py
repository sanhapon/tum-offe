from __future__ import annotations

from typing import Any, Literal, TypedDict, get_args
from pydantic import BaseModel, Field, field_validator

SpeakerId = Literal["tum", "prae", "boss", "thungngoen", "narrator"]
TimeOfDay = Literal["morning", "noon", "afternoon", "evening", "night"]
SceneMood = Literal["happy", "neutral", "shock", "angry", "deadpan"]
SceneSetting = Literal["bedroom", "mall", "office"]
ScenePose = Literal["idle", "phone_text", "selfie", "coffee_strut", "panic"]
SfxTag = Literal[
    "sparkle_shock",
    "slap_punch",
    "pop_cool",
    "phone_ring",
    "elevator_ding",
    "record_scratch",
    "swoosh_zoom",
    "awkward_chime",
    "dramatic_boom",
    "notification_ping",
]
CameraMotion = Literal["zoom_in", "zoom_out", "pan_left", "pan_right", "punch_zoom"]


class DialogueLine(BaseModel):
    speaker: SpeakerId = Field(description="Character speaking this line")
    text: str = Field(
        description="Natural conversational Thai dialogue. ALWAYS use 'ตั้ม', NEVER 'ไอ้ตั้ม'."
    )


class SceneSpec(BaseModel):
    id: str = Field(description="Scene ID like b01, b02, b03, b04, b05")
    time_badge: str = Field(
        description="Short Thai time/location pill for top-left badge, e.g. '08:45 น. · ออฟฟิศ'"
    )
    headline: str = Field(
        description="Punchy Thai top-zone headline (max 36 chars, never collides with bottom TikTok bar)"
    )
    dialogues: list[DialogueLine] = Field(
        min_length=1,
        max_length=2,
        description="1-2 short natural Thai voiceover lines for this beat",
    )
    characters: list[SpeakerId] = Field(
        description="Characters visible in this scene, e.g. ['tum', 'boss']"
    )
    visual_prompt: str = Field(
        description=(
            "Detailed English visual scene description for 9:16 vertical Korean-Thai comedy webtoon "
            "manhwa illustration. Describe exact pose, facial expression, setting, lighting, and "
            "explicitly keep the top 22% relatively clean for the Thai headline banner and NO text inside the image."
        )
    )
    time_of_day: TimeOfDay = Field(default="afternoon")
    setting: SceneSetting = Field(
        default="mall",
        description="3D room setting: 'bedroom' (home/condo), 'mall' (cafe/luxury mall/studio), or 'office' (workplace)",
    )
    mood: SceneMood = Field(
        default="neutral",
        description="Lead character facial expression: 'happy' (smug/flexing/smiling), 'neutral', 'shock' (panicked/busted), 'angry', or 'deadpan'",
    )
    pose: ScenePose = Field(
        default="idle",
        description="Lead character gesture/prop: 'selfie', 'phone_text', 'coffee_strut', 'panic', or 'idle'",
    )
    sfx: SfxTag = Field(default="sparkle_shock")
    camera_motion: CameraMotion = Field(default="zoom_in")
    pause_after_sec: float = Field(default=0.38, ge=0.2, le=0.8)

    @field_validator("time_of_day", mode="before")
    @classmethod
    def _coerce_tod(cls, v: Any) -> str:
        return v if v in get_args(TimeOfDay) else "afternoon"

    @field_validator("setting", mode="before")
    @classmethod
    def _coerce_setting(cls, v: Any) -> str:
        return v if v in get_args(SceneSetting) else "mall"

    @field_validator("mood", mode="before")
    @classmethod
    def _coerce_mood(cls, v: Any) -> str:
        return v if v in get_args(SceneMood) else "neutral"

    @field_validator("pose", mode="before")
    @classmethod
    def _coerce_pose(cls, v: Any) -> str:
        return v if v in get_args(ScenePose) else "idle"

    @field_validator("sfx", mode="before")
    @classmethod
    def _coerce_sfx(cls, v: Any) -> str:
        return v if v in get_args(SfxTag) else "pop_cool"

    @field_validator("camera_motion", mode="before")
    @classmethod
    def _coerce_cam(cls, v: Any) -> str:
        return v if v in get_args(CameraMotion) else "zoom_in"


class StoryPlan(BaseModel):
    episode_slug: str = Field(description="Short ASCII snake_case slug, e.g. fake_sick_mall")
    title_th: str = Field(description="Short catchy Thai episode title")
    hook_summary: str = Field(description="One-sentence summary of the comedic hook & payoff")
    scenes: list[SceneSpec] = Field(min_length=4, max_length=7)


class QAVerdict(BaseModel):
    passed: bool = Field(description="True only if image matches character identity, lighting, and has no garbled text")
    issues: list[str] = Field(default_factory=list, description="Specific issues found if failed")
    fix_instruction: str = Field(
        default="",
        description="Concrete English prompt adjustment to fix the issue on retry",
    )


class SceneAsset(TypedDict, total=False):
    scene_id: str
    image_path: str
    audio_paths: list[str]
    audio_speakers: list[str]
    qa_passed: bool
    qa_issues: list[str]
    qa_fix_instruction: str
    retry_count: int


class PipelineState(TypedDict, total=False):
    # Inputs
    user_prompt: str
    mode: Literal["ai", "free", "toon3d", "demo"]
    llm_provider: Literal["auto", "groq", "gemini"]
    tts_provider: Literal["auto", "edge", "gemini"]
    output_dir: str
    max_qa_retries: int
    fps: int
    resolution: tuple[int, int]

    # Stage 1: Director
    story: StoryPlan

    # Stage 2: Casting & Style
    casting_refs: dict[str, list[str]]
    style_master_path: str | None

    # Stage 3 & 4: Assets + Vision QA
    assets: dict[str, SceneAsset]
    failed_scene_ids: list[str]
    qa_round: int

    # Stage 5: Render outputs
    timeline_path: str
    audio_mix_path: str
    video_path: str
    preview_frame_path: str
    total_duration_sec: float
    estimated_cost_thb: float
    logs: list[str]
