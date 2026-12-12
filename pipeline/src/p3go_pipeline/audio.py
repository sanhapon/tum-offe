"""Stage 3 (Audio) & Stage 5 (Audio Mix): Gemini TTS + silence compaction + procedural SFX (NO BGM)."""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
from google import genai
from google.genai import types
from scipy.io import wavfile

from .characters import CharacterCatalog
from .schemas import SceneSpec, StoryPlan
from .sfx import SR, synthesize_sfx

DEMO_VO_DIR = Path("/Users/sanhapon/video-projects/tum2d_engine/ep15_wrong_wave/vo")


def _ffmpeg_bin() -> str:
    return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def _write_pcm16_wav(pcm_bytes: bytes, out_path: Path, sample_rate: int = 24000) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)


EDGE_VOICES: dict[str, tuple[str, str, str]] = {
    # (voice_id, rate, pitch) — Microsoft Edge Neural Thai Voices (0 THB)
    "tum": ("th-TH-NiwatNeural", "+14%", "+2Hz"),
    "prae": ("th-TH-PremwadeeNeural", "+8%", "+4Hz"),
    "boss": ("th-TH-NiwatNeural", "+4%", "-22Hz"),
    "thungngoen": ("th-TH-NiwatNeural", "+8%", "-8Hz"),
    "narrator": ("th-TH-NiwatNeural", "+12%", "+0Hz"),
}


async def _edge_tts_to_mp3(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def resolve_tts_provider(mode: str, tts_provider: str = "auto") -> str:
    if tts_provider in ("edge", "gemini"):
        return tts_provider
    if mode == "demo":
        return "demo"
    if mode in ("free", "toon3d"):
        return "edge"
    return "gemini"


def generate_tts_line(
    text: str,
    voice_name: str,
    out_wav: Path,
    mode: str = "ai",
    speaker: str = "tum",
    tts_provider: str = "auto",
    demo_index: int = 0,
) -> Path:
    """Generate a single spoken Thai WAV line via Gemini TTS, free edge-tts, or demo clip."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    provider = resolve_tts_provider(mode, tts_provider)

    if provider == "edge":
        ev, erate, epitch = EDGE_VOICES.get(speaker, EDGE_VOICES["tum"])
        tmp_mp3 = out_wav.with_suffix(".mp3")
        asyncio.run(_edge_tts_to_mp3(text, ev, erate, epitch, tmp_mp3))
        subprocess.run(
            [
                _ffmpeg_bin(),
                "-y",
                "-i",
                str(tmp_mp3),
                "-ar",
                str(SR),
                "-ac",
                "1",
                str(out_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tmp_mp3.unlink(missing_ok=True)
        return out_wav

    if provider == "demo":
        # Reuse existing real Tum2D Thai VO samples if available locally, else synthesize crisp speech-cadence placeholder
        demo_candidates = ["b01.wav", "b02.wav", "b03.wav", "b04a_tum.wav", "b05.wav"]
        cand = DEMO_VO_DIR / demo_candidates[demo_index % len(demo_candidates)]
        if cand.exists():
            shutil.copy2(cand, out_wav)
            return out_wav

        # Pure offline fallback tone cadence (3.0s)
        dur = max(2.2, min(4.2, len(text) * 0.055))
        t = np.linspace(0.0, dur, int(24000 * dur), endpoint=False)
        sig = 0.08 * np.sin(2 * np.pi * 240 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 6 * t))
        wavfile.write(str(out_wav), 24000, (sig * 32767).astype(np.int16))
        return out_wav

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini TTS in --mode ai.")

    model_name = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
    client = genai.Client(api_key=api_key)

    prompt = (
        "Speak this Thai comedy webtoon dialogue naturally with lively expressive timing "
        "(no extra commentary, speak only the line):\n"
        f"{text}"
    )

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                )
            ),
        ),
    )

    audio_bytes: bytes | None = None
    mime_type = ""
    if response.candidates:
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.data:
                audio_bytes = part.inline_data.data
                mime_type = part.inline_data.mime_type or ""
                break

    if not audio_bytes:
        raise RuntimeError(f"Gemini TTS returned no audio bytes for voice={voice_name}")

    # Gemini TTS typically returns raw audio/L16;codec=pcm;rate=24000
    if "wav" in mime_type.lower():
        out_wav.write_bytes(audio_bytes)
    else:
        rate = 24000
        if "rate=" in mime_type:
            try:
                rate = int(mime_type.split("rate=")[1].split(";")[0])
            except ValueError:
                rate = 24000
        _write_pcm16_wav(audio_bytes, out_wav, sample_rate=rate)

    return out_wav


def compact_internal_silences(
    arr: np.ndarray,
    rms_thresh: float = 0.013,
    max_sil_sec: float = 0.20,
    min_run_sec: float = 0.30,
) -> np.ndarray:
    """Tighten dead air inside a spoken clip while preserving natural breath rhythm."""
    frame = int(0.02 * SR)
    n_frames = len(arr) // frame
    if n_frames < 6:
        return arr
    rms_f = np.array(
        [np.sqrt(np.mean(arr[k * frame : (k + 1) * frame] ** 2)) for k in range(n_frames)]
    )
    speech_f = rms_f >= rms_thresh
    speech_f = np.convolve(speech_f.astype(np.int32), [1, 1, 1], mode="same") > 0

    out: list[np.ndarray] = []
    i = 0
    min_f = max(2, int(round(min_run_sec / 0.02)))
    keep = int(max_sil_sec * SR)
    while i < n_frames:
        j = i + 1
        if speech_f[i]:
            while j < n_frames and speech_f[j]:
                j += 1
            out.append(arr[i * frame : j * frame])
        else:
            while j < n_frames and not speech_f[j]:
                j += 1
            seg = arr[i * frame : j * frame]
            if (j - i) >= min_f and len(seg) > keep:
                half = keep // 2
                out.append(seg[:half])
                out.append(seg[-half:])
            else:
                out.append(seg)
        i = j
    if n_frames * frame < len(arr):
        out.append(arr[n_frames * frame :])
    return np.concatenate(out)


def _normalize_vo_clip(src_wav: Path, tempo: float = 1.16, target_rms: float = 0.22, is_first: bool = False) -> np.ndarray:
    norm_wav = src_wav.with_name(f"{src_wav.stem}_norm.wav")
    subprocess.run(
        [
            _ffmpeg_bin(),
            "-y",
            "-i",
            str(src_wav),
            "-af",
            f"atempo={tempo:.3f}",
            "-ar",
            str(SR),
            "-ac",
            "1",
            str(norm_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _, data = wavfile.read(str(norm_wav))
    arr = data.astype(np.float64) / 32768.0
    nz = np.where(np.abs(arr) > 0.008)[0]
    if len(nz) > 0:
        pre = int(0.012 * SR) if is_first else int(0.018 * SR)
        post = int(0.050 * SR)
        arr = arr[max(0, nz[0] - pre) : min(len(arr), nz[-1] + post)]
    arr = compact_internal_silences(arr)
    rms = float(np.sqrt(np.mean(arr**2) + 1e-12))
    return np.clip(arr * (target_rms / rms), -0.95, 0.95)


def mix_episode_audio(
    story: StoryPlan,
    scene_audio_files: dict[str, list[tuple[str, Path]]],
    catalog: CharacterCatalog,
    out_dir: Path,
    fps: int = 60,
    mode: str = "ai",
    tts_provider: str = "auto",
) -> tuple[Path, dict[str, Any]]:
    """Deterministically mix all VO clips + punchy procedural SFX (NO BGM) and compute exact timeline."""
    cursor = 0.0
    timeline: list[dict[str, Any]] = []
    chunks: list[np.ndarray] = []
    sfx_events: list[tuple[float, float, str, int]] = []
    resolved_tts = resolve_tts_provider(mode, tts_provider)

    for idx, scene in enumerate(story.scenes):
        line_pairs = scene_audio_files[scene.id]
        scene_chunks: list[np.ndarray] = []
        for l_idx, (speaker, wav_path) in enumerate(line_pairs):
            prof = catalog.get(speaker)
            # edge-tts already applies our exact rate/pitch, so keep tempo=1.0
            tempo = 1.0 if resolved_tts == "edge" else prof.voice_tempo
            clip = _normalize_vo_clip(
                wav_path,
                tempo=tempo,
                target_rms=0.23 if speaker == "boss" else 0.22,
                is_first=(idx == 0 and l_idx == 0),
            )
            scene_chunks.append(clip)
            if l_idx < len(line_pairs) - 1:
                scene_chunks.append(np.zeros(int(0.26 * SR), dtype=np.float64))

        scene_vo = np.concatenate(scene_chunks)
        dur = len(scene_vo) / float(SR)
        pause = scene.pause_after_sec

        timeline.append(
            {
                "id": scene.id,
                "time_badge": scene.time_badge,
                "headline": scene.headline,
                "characters": scene.characters,
                "setting": scene.setting,
                "mood": scene.mood,
                "pose": scene.pose,
                "start": round(cursor, 3),
                "end": round(cursor + dur, 3),
                "clip_duration": round(dur + pause, 3),
                "pause": pause,
                "sfx": scene.sfx,
                "camera_motion": scene.camera_motion,
            }
        )
        sfx_events.append((cursor, dur + pause, scene.sfx, 1000 + idx * 37))
        chunks.extend([scene_vo, np.zeros(int(pause * SR), dtype=np.float64)])
        cursor += dur + pause

    vo_track = np.concatenate(chunks)
    mix = vo_track.copy() * 0.96

    for pos_sec, seg_dur, sfx_kind, seed in sfx_events:
        sx = synthesize_sfx(sfx_kind, seg_dur, seed=seed)
        pos = int(pos_sec * SR)
        end = min(len(mix), pos + len(sx))
        if end > pos:
            mix[pos:end] += sx[: end - pos]

    peak = float(np.max(np.abs(mix)))
    if peak > 0.95:
        mix = mix / peak * 0.94

    out_wav = out_dir / "audio_mix.wav"
    wavfile.write(str(out_wav), SR, (mix * 32767).astype(np.int16))

    total_sec = len(mix) / float(SR)
    total_frames = int(round(total_sec * fps))
    spf = SR / float(fps)
    lip_env = []
    for fi in range(total_frames):
        s0, s1 = int(fi * spf), min(len(vo_track), int((fi + 1) * spf))
        rms = float(np.sqrt(np.mean(vo_track[s0:s1] ** 2))) if s1 > s0 else 0.0
        lip_env.append(round(min(1.0, rms * 3.8), 2))

    timeline_data = {
        "episode_slug": story.episode_slug,
        "title_th": story.title_th,
        "total_sec": round(total_sec, 3),
        "fps": fps,
        "total_frames": total_frames,
        "bgm": False,
        "timeline": timeline,
        "lip_env": lip_env,
    }
    return out_wav, timeline_data
