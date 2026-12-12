"""LangGraph 5-Stage Agentic Video Pipeline with Vision QA Retry Loop & Guardrails."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal

from langgraph.graph import END, START, StateGraph

from .audio import generate_tts_line, mix_episode_audio, resolve_tts_provider
from .characters import CharacterCatalog
from .director import generate_story_plan
from .renderer import render_final_video
from .schemas import PipelineState, SceneAsset
from .toon3d import render_toon3d_video
from .visuals import generate_scene_image, run_vision_qa

# Approximate Gemini API unit cost in THB (for local cost visibility)
COST_THB_DIRECTOR = 0.05
COST_THB_PER_IMAGE = 1.35
COST_THB_PER_TTS_LINE = 0.12
COST_THB_PER_QA = 0.04


def _append_log(state: PipelineState, msg: str) -> list[str]:
    logs = list(state.get("logs") or [])
    logs.append(msg)
    return logs


def director_node(state: PipelineState) -> PipelineState:
    mode = state.get("mode", "ai")
    llm_provider = state.get("llm_provider", "auto")
    story, used_llm = generate_story_plan(
        state["user_prompt"],
        mode=mode,
        llm_provider=llm_provider,
    )

    base_out = Path(state["output_dir"]) / story.episode_slug
    base_out.mkdir(parents=True, exist_ok=True)
    (base_out / "story.json").write_text(
        story.model_dump_json(indent=2), encoding="utf-8"
    )

    cost = float(state.get("estimated_cost_thb", 0.0))
    if used_llm.startswith("gemini:"):
        cost += COST_THB_DIRECTOR

    return {
        "story": story,
        "output_dir": str(base_out),
        "estimated_cost_thb": round(cost, 2),
        "logs": _append_log(
            state,
            f"[1/5 Director ({used_llm})] Planned {len(story.scenes)} scenes: '{story.title_th}' ({story.episode_slug})",
        ),
    }


def casting_node(state: PipelineState) -> PipelineState:
    catalog = CharacterCatalog()
    story = state["story"]
    casting_refs: dict[str, list[str]] = {}
    for scene in story.scenes:
        casting_refs[scene.id] = catalog.refs_for_scene(scene.characters)

    ref_summary = ", ".join(f"{sid}:{len(refs)}refs" for sid, refs in casting_refs.items())
    return {
        "casting_refs": casting_refs,
        "style_master_path": catalog.style_master_path,
        "logs": _append_log(state, f"[2/5 Casting] Resolved Master Character Lock refs ({ref_summary})"),
    }


def produce_assets_node(state: PipelineState) -> PipelineState:
    """Stage 3: Parallel Fan-out — generate 9:16 images + per-speaker Thai TTS audio simultaneously."""
    story = state["story"]
    mode = state.get("mode", "ai")
    out_dir = Path(state["output_dir"])
    casting_refs = state["casting_refs"]
    catalog = CharacterCatalog()

    assets: dict[str, SceneAsset] = dict(state.get("assets") or {})
    failed_ids = set(state.get("failed_scene_ids") or [])
    is_retry_pass = len(failed_ids) > 0

    img_dir = out_dir / "img"
    vo_dir = out_dir / "vo"
    img_dir.mkdir(parents=True, exist_ok=True)
    vo_dir.mkdir(parents=True, exist_ok=True)

    cost = float(state.get("estimated_cost_thb", 0.0))
    tasks_to_run = []

    def _job_image(idx: int, scene_id: str, fix_instruction: str) -> tuple[str, str, Path]:
        scene = story.scenes[idx]
        path = generate_scene_image(
            scene=scene,
            ref_paths=casting_refs.get(scene_id, []),
            catalog=catalog,
            out_path=img_dir / f"{scene_id}.png",
            mode=mode,
            scene_index=idx,
            fix_instruction=fix_instruction,
            resolution=state.get("resolution", (1080, 1920)),
        )
        return ("image", scene_id, path)

    tts_provider = state.get("tts_provider", "auto")
    resolved_tts = resolve_tts_provider(mode, tts_provider)

    def _job_tts(idx: int, scene_id: str, line_idx: int) -> tuple[str, str, int, str, Path]:
        scene = story.scenes[idx]
        line = scene.dialogues[line_idx]
        prof = catalog.get(line.speaker)
        wav_path = vo_dir / f"{scene_id}_{line_idx:02d}_{line.speaker}.wav"
        generate_tts_line(
            text=line.text,
            voice_name=prof.voice_name,
            out_wav=wav_path,
            mode=mode,
            speaker=line.speaker,
            tts_provider=tts_provider,
            demo_index=idx,
        )
        return ("tts", scene_id, line_idx, line.speaker, wav_path)

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = []
        for idx, scene in enumerate(story.scenes):
            existing = assets.get(scene.id, {"scene_id": scene.id, "retry_count": 0})
            if mode != "toon3d" and (not is_retry_pass or scene.id in failed_ids):
                fix = existing.get("qa_fix_instruction", "") if is_retry_pass else ""
                futures.append(pool.submit(_job_image, idx, scene.id, fix))
                if mode == "ai":
                    cost += COST_THB_PER_IMAGE

            if not is_retry_pass:
                for l_idx in range(len(scene.dialogues)):
                    futures.append(pool.submit(_job_tts, idx, scene.id, l_idx))
                    if resolved_tts == "gemini":
                        cost += COST_THB_PER_TTS_LINE

        tts_collector: dict[str, dict[int, tuple[str, str]]] = {}
        for fut in as_completed(futures):
            res = fut.result()
            if res[0] == "image":
                _, sid, img_path = res
                entry = assets.setdefault(sid, {"scene_id": sid, "retry_count": 0})
                entry["image_path"] = str(img_path)
                if is_retry_pass:
                    entry["retry_count"] = int(entry.get("retry_count", 0)) + 1
                tasks_to_run.append(f"img:{sid}")
            else:
                _, sid, l_idx, speaker, wav_path = res
                tts_collector.setdefault(sid, {})[l_idx] = (speaker, str(wav_path))
                tasks_to_run.append(f"tts:{sid}_{l_idx}")

        for sid, line_map in tts_collector.items():
            ordered = [line_map[k] for k in sorted(line_map.keys())]
            entry = assets.setdefault(sid, {"scene_id": sid, "retry_count": 0})
            entry["audio_speakers"] = [sp for sp, _ in ordered]
            entry["audio_paths"] = [p for _, p in ordered]

    stage_label = "[3/5 Assets Retry]" if is_retry_pass else f"[3/5 Assets Fan-out (tts={resolved_tts})]"
    return {
        "assets": assets,
        "failed_scene_ids": [],
        "estimated_cost_thb": round(cost, 2),
        "logs": _append_log(state, f"{stage_label} Produced {len(tasks_to_run)} assets in parallel"),
    }


def vision_qa_node(state: PipelineState) -> PipelineState:
    """Stage 4: Vision QA Critic Agent — inspect generated panels against Master Character Refs."""
    story = state["story"]
    mode = state.get("mode", "ai")
    casting_refs = state["casting_refs"]
    assets = dict(state["assets"])
    qa_round = int(state.get("qa_round", 0)) + 1
    cost = float(state.get("estimated_cost_thb", 0.0))

    failed: list[str] = []
    max_retries = int(state.get("max_qa_retries", 2))

    def _inspect(scene):
        entry = assets[scene.id]
        if entry.get("qa_passed") or mode == "toon3d":
            return scene.id, None
        verdict = run_vision_qa(
            scene=scene,
            generated_image_path=Path(entry["image_path"]),
            ref_paths=casting_refs.get(scene.id, []),
            mode=mode,
        )
        return scene.id, verdict

    with ThreadPoolExecutor(max_workers=5) as pool:
        for sid, verdict in pool.map(_inspect, story.scenes):
            if verdict is None:
                continue
            if mode == "ai":
                cost += COST_THB_PER_QA
            entry = assets[sid]
            entry["qa_passed"] = verdict.passed
            entry["qa_issues"] = verdict.issues
            entry["qa_fix_instruction"] = verdict.fix_instruction
            if not verdict.passed and int(entry.get("retry_count", 0)) < max_retries:
                failed.append(sid)

    status = "ALL PASSED" if not failed else f"RETRYING {', '.join(failed)} (round {qa_round})"
    return {
        "assets": assets,
        "failed_scene_ids": failed,
        "qa_round": qa_round,
        "estimated_cost_thb": round(cost, 2),
        "logs": _append_log(state, f"[4/5 Vision QA] {status}"),
    }


def _qa_router(state: PipelineState) -> Literal["retry_assets", "render"]:
    if state.get("failed_scene_ids"):
        return "retry_assets"
    return "render"


def render_node(state: PipelineState) -> PipelineState:
    """Stage 5: Deterministic Audio Mixer (no BGM, punchy SFX) + FFmpeg 1080x1920 60 FPS Render."""
    story = state["story"]
    assets = state["assets"]
    out_dir = Path(state["output_dir"])
    fps = int(state.get("fps", 60))
    width, height = state.get("resolution", (1080, 1920))
    catalog = CharacterCatalog()

    scene_audio_files: dict[str, list[tuple[str, Path]]] = {}
    scene_images: dict[str, Path] = {}
    for scene in story.scenes:
        entry = assets[scene.id]
        if "image_path" in entry:
            scene_images[scene.id] = Path(entry["image_path"])
        scene_audio_files[scene.id] = [
            (sp, Path(p))
            for sp, p in zip(entry["audio_speakers"], entry["audio_paths"], strict=True)
        ]

    mode = state.get("mode", "ai")
    audio_mix_wav, timeline_data = mix_episode_audio(
        story=story,
        scene_audio_files=scene_audio_files,
        catalog=catalog,
        out_dir=out_dir,
        fps=fps,
        mode=mode,
        tts_provider=state.get("tts_provider", "auto"),
    )
    timeline_path = out_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline_data, ensure_ascii=False, indent=2), encoding="utf-8")

    if mode == "toon3d":
        video_path, preview_path = render_toon3d_video(
            timeline_data=timeline_data,
            timeline_path=timeline_path,
            audio_mix_wav=audio_mix_wav,
            out_dir=out_dir,
            width=width,
            height=height,
        )
    else:
        video_path, preview_path = render_final_video(
            timeline_data=timeline_data,
            scene_images=scene_images,
            audio_mix_wav=audio_mix_wav,
            out_dir=out_dir,
            width=width,
            height=height,
        )

    return {
        "timeline_path": str(timeline_path),
        "audio_mix_path": str(audio_mix_wav),
        "video_path": str(video_path),
        "preview_frame_path": str(preview_path),
        "total_duration_sec": float(timeline_data["total_sec"]),
        "logs": _append_log(
            state,
            f"[5/5 Render] Finished {timeline_data['total_sec']:.2f}s @ {fps} FPS -> {video_path}",
        ),
    }


def build_pipeline_graph():
    graph = StateGraph(PipelineState)
    graph.add_node("director", director_node)
    graph.add_node("casting", casting_node)
    graph.add_node("produce_assets", produce_assets_node)
    graph.add_node("vision_qa", vision_qa_node)
    graph.add_node("render", render_node)

    graph.add_edge(START, "director")
    graph.add_edge("director", "casting")
    graph.add_edge("casting", "produce_assets")
    graph.add_edge("produce_assets", "vision_qa")
    graph.add_conditional_edges(
        "vision_qa",
        _qa_router,
        {
            "retry_assets": "produce_assets",
            "render": "render",
        },
    )
    graph.add_edge("render", END)
    return graph.compile()
