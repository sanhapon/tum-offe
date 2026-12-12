from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_MANIFEST_PATH = Path("/Users/sanhapon/video-projects/tum2d_engine/characters/manifest.json")
FALLBACK_STATIC_DIR = Path(__file__).resolve().parents[4] / "static" / "images" / "characters"


@dataclass(frozen=True)
class CharacterProfile:
    id: str
    thai_name: str
    voice_name: str
    voice_tempo: float
    visual_description: str
    ref_images: tuple[str, ...]


# Voice mapping using Gemini TTS catalog voices (all work cleanly with 1 GEMINI_API_KEY)
DEFAULT_VOICES: dict[str, tuple[str, float]] = {
    "tum": ("Puck", 1.18),          # Energetic witty young Thai male lead
    "prae": ("Achernar", 1.12),     # Warm polite young female office worker
    "boss": ("Alnilam", 1.10),      # Calm deadpan deeper male corporate boss
    "thungngoen": ("Fenrir", 1.15), # Grumpy deadpan orange cat narrator
    "narrator": ("Puck", 1.18),
}

DEFAULT_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "tum": (
        "ตั้ม",
        "Tum (ตั้ม): handsome young Thai office worker man in his mid-20s in 2D Korean-Thai comedy webtoon manhwa style, tousled black hair, thick neat eyebrows, light-blue collared button-up office shirt with rolled sleeves and loosened navy necktie, silver wristwatch, dark navy trousers.",
    ),
    "prae": (
        "น้องแพร",
        "Prae (น้องแพร): cute polite 24-year-old Thai female office worker with shoulder-length dark brown hair styled half-up, round gold-wire glasses, crisp white collared shirt, soft pastel rose-pink knit cardigan, cream-beige A-line skirt.",
    ),
    "boss": (
        "บอส",
        "Boss (บอส): deadpan calm Thai corporate manager in his late 30s-40s in 2D Korean-Thai comedy webtoon style, neat combed-back dark hair, crisp tailored charcoal suit jacket, white dress shirt, subtle unimpressed expression.",
    ),
    "thungngoen": (
        "เจ้าถุงเงิน",
        "Thungngoen (เจ้าถุงเงิน): chubby round orange tabby cat in 2D Korean-Thai comedy webtoon style with white muzzle/chest/paws, red collar with gold bell, iconic deadpan half-closed side-eye expression.",
    ),
    "narrator": ("ผู้บรรยาย", ""),
}


class CharacterCatalog:
    def __init__(self, manifest_path: Path | None = None) -> None:
        env_path = os.getenv("CHARACTER_MANIFEST_PATH")
        self.manifest_path = Path(env_path) if env_path else (manifest_path or DEFAULT_MANIFEST_PATH)
        self.raw_manifest: dict[str, Any] = {}
        self.style_master_path: str | None = None
        self.profiles: dict[str, CharacterProfile] = {}
        self._load()

    def _load(self) -> None:
        if self.manifest_path.exists():
            try:
                self.raw_manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            except Exception:
                self.raw_manifest = {}

        sm = self.raw_manifest.get("style_master_local")
        if sm and Path(sm).exists():
            self.style_master_path = str(sm)

        manifest_chars = self.raw_manifest.get("characters", {})

        for cid, (thai_name, desc) in DEFAULT_DESCRIPTIONS.items():
            voice_name, tempo = DEFAULT_VOICES.get(cid, ("Puck", 1.16))
            refs: list[str] = []

            entry = manifest_chars.get(cid, {})
            sheets = entry.get("sheets", {})
            for sheet_key in ("turnaround_4k", "expressions_4k"):
                local = sheets.get(sheet_key, {}).get("local")
                if local and Path(local).exists():
                    refs.append(str(local))

            # Fallback to static webp previews in the repo if 4K sheets aren't present (e.g. cloud container)
            if not refs:
                fallback = FALLBACK_STATIC_DIR / f"{cid}.webp"
                if fallback.exists():
                    refs.append(str(fallback))

            self.profiles[cid] = CharacterProfile(
                id=cid,
                thai_name=entry.get("thai_name", thai_name),
                voice_name=voice_name,
                voice_tempo=tempo,
                visual_description=desc,
                ref_images=tuple(refs),
            )

    def get(self, character_id: str) -> CharacterProfile:
        return self.profiles.get(character_id, self.profiles["tum"])

    def refs_for_scene(self, character_ids: list[str]) -> list[str]:
        """Collect up to 3 best reference images for the characters in a scene (1 turnaround per character)."""
        paths: list[str] = []
        for cid in character_ids:
            prof = self.profiles.get(cid)
            if prof and prof.ref_images:
                paths.append(prof.ref_images[0])
        if self.style_master_path and len(paths) < 4:
            paths.append(self.style_master_path)
        return paths
