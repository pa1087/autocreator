"""Command-line entry point for AutoCreator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .probe import probe_video
from .renderer import render_vertical


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render a source video as a vertical Reel.")
    parser.add_argument("source", type=Path, help="Path to the source video")
    parser.add_argument("--subtitles", type=Path, help="Optional SRT subtitle file")
    parser.add_argument("--music", type=Path, help="Optional owned/licensed background music")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--caption", default="Your caption will be generated here in a future release.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    metadata = probe_video(args.source)
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    video_path = render_vertical(
        args.source,
        output_dir / "final-video.mp4",
        subtitles=args.subtitles,
        music=args.music,
    )
    (output_dir / "caption.txt").write_text(args.caption + "\n", encoding="utf-8")
    plan = {
        "source": metadata,
        "output": str(video_path),
        "format": {"width": 1080, "height": 1920, "aspect_ratio": "9:16"},
        "features": {
            "subtitles_burned_in": bool(args.subtitles),
            "background_music_added": bool(args.music),
            "automatic_scene_selection": False,
            "automatic_transcription": False,
            "ai_hook_generation": False,
        },
    }
    (output_dir / "edit-plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered video: {video_path}")
    return 0
