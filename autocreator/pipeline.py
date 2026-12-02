"""Command-line entry point for AutoCreator."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .activity import detect_visual_activity
from .action_recognition import recognize_video_actions
from .event_recognition import DEFAULT_EVENT_LABELS, recognize_scene_events
from .edit_plan import create_edit_decision_list
from .hooks import write_hook_suggestions
from .moments import find_moments
from .probe import probe_video
from .renderer import render_edit_decision_list, render_vertical
from .scenes import detect_scenes
from .transcribe import transcribe_video
from .visual import describe_scenes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render a source video as a vertical Reel.")
    parser.add_argument("source", type=Path, help="Path to the source video")
    parser.add_argument("--subtitles", type=Path, help="Optional existing SRT subtitle file")
    parser.add_argument("--music", type=Path, help="Optional owned/licensed background music")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--caption", default="Your caption will be generated here in a future release.")
    parser.add_argument("--title", help="Optional opening hook displayed near the top for the first 5 seconds")
    parser.add_argument(
        "--transcribe",
        action="store_true",
        help="Transcribe speech locally with Whisper and generate transcript.txt and captions.srt",
    )
    parser.add_argument(
        "--whisper-model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large-v3"],
        help="Whisper model size (default: base; larger models need more memory)",
    )
    parser.add_argument(
        "--detect-scenes",
        action="store_true",
        help="Detect visual shot boundaries and write scenes.json (requires the vision extra)",
    )
    parser.add_argument(
        "--describe-scenes",
        action="store_true",
        help="Caption one representative frame per scene with a local BLIP model",
    )
    parser.add_argument(
        "--visual-samples-per-scene",
        type=int,
        default=3,
        help="Number of frames to caption per scene (default: 3)",
    )
    parser.add_argument(
        "--visual-change-threshold",
        type=float,
        default=0.08,
        help="Threshold for flagging large sampled-frame changes (0-1; default: 0.08)",
    )
    parser.add_argument(
        "--recognize-actions", action="store_true",
        help="Classify short video clips with local R3D-18 (requires the action extra)",
    )
    parser.add_argument("--action-clips-per-scene", type=int, default=1, help="Temporal clips to sample per scene (default: 1)")
    parser.add_argument("--action-clip-seconds", type=float, default=1.0, help="Duration of each sampled action clip in seconds (default: 1)")
    parser.add_argument(
        "--recognize-events", action="store_true",
        help="Tag sampled frames with local CLIP semantic labels (requires vision and captioning extras)",
    )
    parser.add_argument("--event-model", default="openai/clip-vit-base-patch32", help="Local zero-shot image classification model ID")
    parser.add_argument("--event-labels", nargs="+", default=None, help="Optional candidate event labels; provide at least two")
    parser.add_argument("--auto-edit", action="store_true", help="Analyze, select, cut, and render a vertical Reel from the best-moment edit plan")
    parser.add_argument("--create-edit-plan", action="store_true", help="Build a human-reviewable edit decision list from ranked moments")
    parser.add_argument("--edit-plan-clips", type=int, default=3, help="Maximum selected clips (default: 3)")
    parser.add_argument("--edit-plan-duration", type=float, default=90.0, help="Target planned duration in seconds (default: 90)")
    parser.add_argument(
        "--find-moments",
        action="store_true",
        help="Transcribe and detect shots, then rank 15-60 second clip candidates",
    )
    parser.add_argument(
        "--scene-threshold",
        type=float,
        default=27.0,
        help="Shot-change sensitivity; lower values detect more cuts (default: 27)",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    metadata = probe_video(args.source)
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    generated_srt = None
    run_transcription = args.transcribe or args.find_moments or args.create_edit_plan or args.auto_edit
    run_scene_detection = args.detect_scenes or args.find_moments or args.create_edit_plan or args.auto_edit or args.describe_scenes or args.recognize_events or args.recognize_actions
    if run_transcription:
        transcript_path, generated_srt = transcribe_video(
            args.source, output_dir, model_size=args.whisper_model
        )
        print(f"Transcript: {transcript_path}")
        print(f"Subtitles: {generated_srt}")

    scenes_path = None
    if run_scene_detection:
        scenes_path = detect_scenes(
            args.source, output_dir, threshold=args.scene_threshold
        )
        # PySceneDetect can return no scenes for very short or unusual inputs.
        # Preserve the source as one candidate scene rather than producing an
        # empty edit plan that fails later during rendering.
        scene_payload = json.loads(scenes_path.read_text(encoding="utf-8"))
        if not scene_payload.get("scenes") and metadata["duration"] > 0:
            scene_payload["scenes"] = [{
                "scene": 1,
                "start_seconds": 0.0,
                "end_seconds": round(float(metadata["duration"]), 3),
                "duration_seconds": round(float(metadata["duration"]), 3),
            }]
            scene_payload["scene_count"] = 1
            scene_payload["fallback"] = "entire source video; scene detector returned no boundaries"
            scenes_path.write_text(json.dumps(scene_payload, indent=2) + "\n", encoding="utf-8")
        print(f"Scene boundaries: {scenes_path}")

    visual_path = None
    if args.describe_scenes:
        visual_path = describe_scenes(
            args.source, scenes_path, output_dir,
            samples_per_scene=args.visual_samples_per_scene,
        )
        print(f"Visual descriptions: {visual_path}")
        visual_payload = json.loads(visual_path.read_text(encoding="utf-8"))
        activity_events = detect_visual_activity(
            visual_payload.get("scenes", []),
            change_threshold=args.visual_change_threshold,
        )
        activity_path = output_dir / "visual-activity.json"
        activity_path.write_text(json.dumps({
            "method": "thresholded pixel-level differences between sampled frames",
            "semantic_action_recognition": False,
            "threshold": args.visual_change_threshold,
            "event_count": len(activity_events),
            "events": activity_events,
            "limitations": "A high visual-change score does not identify the action or its cause; camera movement, cuts, lighting, and object movement can all contribute.",
        }, indent=2) + "\n", encoding="utf-8")
        print(f"Visual activity intervals: {activity_path}")

    recognized_actions_path = None
    if args.recognize_actions:
        recognized_actions_path = recognize_video_actions(
            args.source, scenes_path, output_dir,
            clips_per_scene=args.action_clips_per_scene,
            clip_seconds=args.action_clip_seconds,
        )
        print(f"Recognized temporal actions: {recognized_actions_path}")

    semantic_events_path = None
    if args.recognize_events:
        semantic_events_path = recognize_scene_events(
            args.source, scenes_path, output_dir,
            model_id=args.event_model,
            samples_per_scene=args.visual_samples_per_scene,
            candidate_labels=args.event_labels or DEFAULT_EVENT_LABELS,
        )
        print(f"Semantic frame events: {semantic_events_path}")

    moments_path = None
    if args.find_moments or args.create_edit_plan or args.auto_edit:
        moments_path = find_moments(
            scenes_path, output_dir / "transcript.json", output_dir,
            visual_path=output_dir / "visual-descriptions.json" if visual_path else None,
        )
        print(f"Ranked moments: {moments_path}")
        hooks_path = write_hook_suggestions(moments_path, output_dir)
        print(f"Hook suggestions: {hooks_path}")

    edit_decision_path = None
    if args.create_edit_plan or args.auto_edit:
        edit_decision_path = create_edit_decision_list(
            moments_path, output_dir,
            actions_path=recognized_actions_path,
            limit=args.edit_plan_clips,
            target_duration=args.edit_plan_duration,
        )
        print(f"Edit decision list: {edit_decision_path}")

    subtitles = args.subtitles or generated_srt
    if args.auto_edit:
        video_path = render_edit_decision_list(
            args.source, edit_decision_path, output_dir / "final-video.mp4",
            subtitles=subtitles, music=args.music, title=args.title,
        )
    else:
        video_path = render_vertical(
            args.source, output_dir / "final-video.mp4",
            subtitles=subtitles, music=args.music,
        )
    (output_dir / "caption.txt").write_text(args.caption + "\n", encoding="utf-8")
    plan = {
        "source": metadata,
        "output": str(video_path),
        "scenes_manifest": str(scenes_path) if scenes_path else None,
        "format": {"width": 1080, "height": 1920, "aspect_ratio": "9:16"},
        "features": {
            "subtitles_burned_in": bool(subtitles),
            "background_music_added": bool(args.music),
            "automatic_transcription": bool(run_transcription),
            "visual_scene_detection": bool(run_scene_detection),
            "best_moment_ranking": bool(args.find_moments or args.create_edit_plan or args.auto_edit),
            "reviewable_edit_decision_list": bool(edit_decision_path),
            "automatic_clip_rendering": bool(args.auto_edit),
            "visual_signals_in_moment_ranking": bool(args.find_moments and args.describe_scenes),
            "semantic_scene_understanding": False,
            "semantic_frame_event_tagging": bool(args.recognize_events),
            "temporal_action_recognition": bool(args.recognize_actions),
            "visual_scene_descriptions": bool(args.describe_scenes),
            "multi_frame_visual_timeline": bool(args.describe_scenes),
            "heuristic_visual_activity_detection": bool(args.describe_scenes),
            "local_image_captioning": bool(args.describe_scenes),
            "ai_hook_generation": False,
            "local_hook_suggestions": bool(args.find_moments or args.create_edit_plan or args.auto_edit),
        },
    }
    (output_dir / "edit-plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered video: {video_path}")
    return 0
