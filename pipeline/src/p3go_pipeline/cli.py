"""1-Command CLI entry point for P3GO Phase 1 Agentic Video Pipeline."""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .graph import build_pipeline_graph

DEFAULT_OUTPUT_ROOT = Path(__file__).resolve().parents[2] / "output"


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    load_dotenv()

    parser = argparse.ArgumentParser(
        prog="p3go",
        description="P3GO Phase 1 Agentic Pipeline — 1 command from Thai plot to 1080x1920 60 FPS Webtoon MP4",
    )
    parser.add_argument(
        "--prompt",
        required=True,
        help="Thai video concept / plot (e.g. from Google Sheet waitlist)",
    )
    parser.add_argument(
        "--mode",
        choices=("ai", "free", "toon3d", "demo"),
        default="free",
        help="'toon3d' = 0 THB 2.5D Round-Head Lip-Sync + 3D Toon Scene (Rod Mai style); 'free' = 0 THB Comic Panels; 'ai' = Gemini API; 'demo' = offline",
    )
    parser.add_argument(
        "--llm",
        choices=("auto", "groq", "gemini"),
        default="auto",
        help="Director LLM provider: 'auto' (uses GROQ_API_KEY in free/toon3d if set, else GEMINI_API_KEY), 'groq', or 'gemini'",
    )
    parser.add_argument(
        "--tts",
        choices=("auto", "edge", "gemini"),
        default="auto",
        help="Voiceover TTS provider: 'auto' (edge-tts 0 THB for free/toon3d, gemini for ai), 'edge', or 'gemini'",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=None,
        help="Target FPS (default: 30 for free/toon3d mode, 60 for ai/demo)",
    )
    parser.add_argument(
        "--hd",
        action="store_true",
        help="Force 1080x1920 Full HD even in free/toon3d mode (default is 720x1280)",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=2,
        help="Max Vision QA image retries per scene (default: 2)",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUTPUT_ROOT),
        help="Output base directory",
    )
    args = parser.parse_args()

    fps = args.fps if args.fps is not None else (30 if args.mode in ("free", "toon3d") else 60)
    resolution = (1080, 1920) if (args.mode not in ("free", "toon3d") or args.hd) else (720, 1280)

    console = Console()
    console.print(
        Panel.fit(
            f"[bold orange1]P3GO Agentic Pipeline (Phase 1)[/bold orange1]\n"
            f"Mode: [cyan]{args.mode.upper()}[/cyan] | LLM: [cyan]{args.llm}[/cyan] | TTS: [cyan]{args.tts}[/cyan] | Resolution: [cyan]{resolution[0]}x{resolution[1]} @ {fps} FPS[/cyan]\n"
            f"Prompt: [white]{args.prompt}[/white]",
            border_style="orange1",
        )
    )

    t0 = time.perf_counter()
    app = build_pipeline_graph()

    final_state = app.invoke(
        {
            "user_prompt": args.prompt,
            "mode": args.mode,
            "llm_provider": args.llm,
            "tts_provider": args.tts,
            "output_dir": args.out,
            "max_qa_retries": args.max_retries,
            "fps": fps,
            "resolution": resolution,
            "logs": [],
            "estimated_cost_thb": 0.0,
        }
    )

    elapsed = time.perf_counter() - t0
    for line in final_state.get("logs", []):
        console.print(f"  [green]✓[/green] {line}")

    story = final_state["story"]
    table = Table(title=f"Episode Summary — {story.title_th}", show_lines=False)
    table.add_column("Field", style="bold cyan")
    table.add_column("Value", style="white")
    table.add_row("Output MP4", str(final_state["video_path"]))
    table.add_row("Preview Frame", str(final_state["preview_frame_path"]))
    table.add_row("Duration", f"{final_state['total_duration_sec']:.2f}s ({fps} FPS, {resolution[0]}x{resolution[1]})")
    table.add_row("Scenes", str(len(story.scenes)))
    table.add_row("Elapsed", f"{elapsed:.1f}s")
    table.add_row("Est. API Cost", f"{final_state.get('estimated_cost_thb', 0.0):.2f} THB")
    console.print(table)


if __name__ == "__main__":
    main()
