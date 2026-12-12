# P3GO Agentic Video Pipeline (Phase 1)

Python + **LangGraph** + **Google Gemini API** + **FFmpeg** pipeline for generating vertical 9:16 (1080×1920, 60 FPS) Thai webtoon comedy videos with consistent Master Characters, natural Thai TTS voiceover + punchy synthesized SFX (no BGM), and crisp top-zone Thai typography (no bottom subtitles).

## Quick Start

```bash
cd pipeline
cp .env.example .env
# Put your GEMINI_API_KEY in .env (optional for --mode demo)

# 1. Zero-cost offline end-to-end test (uses local tum2d_engine assets/refs)
.venv/bin/p3go --prompt "ตั้มขี้เกียจไปทำงาน เลยลาป่วยแล้วเผลอโพสต์รูปเดินห้าง เจ้านายมากดไลก์!" --mode demo

# 2. Full AI mode (Gemini 2.5 Flash Director + Gemini Image + Vision QA + Gemini TTS + FFmpeg)
.venv/bin/p3go --prompt "ตั้มขี้เกียจไปทำงาน เลยลาป่วยแล้วเผลอโพสต์รูปเดินห้าง เจ้านายมากดไลก์!" --mode ai
```
