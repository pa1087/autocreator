"""Local Streamlit interface for AutoCreator."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import streamlit as st


def _has_audio(path: Path) -> bool:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe was not found. Install FFmpeg and make sure ffprobe is on PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return bool(result.stdout.strip())


def _combine_videos(video_paths: list[Path], workspace: Path) -> Path:
    """Normalize uploaded clips to matching streams, then concatenate in upload order."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg was not found. Install FFmpeg and make sure it is on PATH.")

    normalized: list[Path] = []
    for index, source in enumerate(video_paths, start=1):
        target = workspace / f"normalized-{index:03d}.mp4"
        video_filter = (
            "[0:v:0]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,fps=30,setsar=1,format=yuv420p[v]"
        )
        command = [ffmpeg, "-y", "-i", str(source)]
        if _has_audio(source):
            command.extend([
                "-filter_complex", f"{video_filter};[0:a:0]aresample=48000,"
                "aformat=sample_fmts=fltp:channel_layouts=stereo[a]",
                "-map", "[v]", "-map", "[a]",
            ])
        else:
            command.extend([
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-filter_complex", video_filter,
                "-map", "[v]", "-map", "1:a:0", "-shortest",
            ])
        command.extend([
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(target),
        ])
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"Could not prepare {source.name}: {(result.stderr or '')[-2500:]}")
        normalized.append(target)

    concat_file = workspace / "clips-to-join.txt"
    concat_file.write_text(
        "".join(f"file '{path.as_posix()}'\\n" for path in normalized),
        encoding="utf-8",
    )
    combined = workspace / "combined-source.mp4"
    result = subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
         "-c", "copy", "-movflags", "+faststart", str(combined)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Could not join the uploaded clips: {(result.stderr or '')[-2500:]}")
    return combined


st.set_page_config(page_title="AutoCreator", page_icon="🎬", layout="wide")
st.title("🎬 AutoCreator")
st.caption("Turn raw videos into a first-pass vertical Reel — processed on your machine.")

st.info(
    "Privacy-first: files are written to a temporary local folder and processed by "
    "the AutoCreator CLI. AI models may download to their normal local cache on first use."
)

with st.sidebar:
    st.header("Edit settings")
    model = st.selectbox("Speech recognition model", ["tiny", "base", "small", "medium", "large-v3"], index=1)
    clip_count = st.slider("Maximum selected clips", min_value=1, max_value=8, value=3)
    opening_title = st.text_input("Opening hook (first 5 seconds)", placeholder="Wait until you see this…")
    target_duration = st.slider("Target Reel duration (seconds)", min_value=15, max_value=180, value=90, step=5)
    use_visual = st.checkbox("Add local scene descriptions (slower)", value=False)
    use_actions = st.checkbox("Add local action estimates (slower)", value=False)

uploaded_files = st.file_uploader(
    "Upload source videos (select multiple clips)",
    type=["mp4", "mov", "m4v", "mkv", "webm"],
    accept_multiple_files=True,
)
music = st.file_uploader("Optional background music (mixed softly under your voice)", type=["mp3", "wav", "m4a", "aac"])
st.caption("Selected videos are joined in the order shown above. Voice audio is cleaned up and normalized automatically. Captions use short phrases near the lower part of the frame. Use music you own or are licensed to use.")

if uploaded_files:
    st.write(f"**Selected videos:** {len(uploaded_files)}")
    for index, video in enumerate(uploaded_files, start=1):
        st.write(f"{index}. {video.name} · {video.size / (1024 * 1024):.1f} MB")

    if st.button("Create my Reel", type="primary", use_container_width=True):
        with tempfile.TemporaryDirectory(prefix="autocreator-ui-") as workspace:
            root = Path(workspace)
            output = root / "output"
            try:
                source_paths = []
                for index, video in enumerate(uploaded_files, start=1):
                    suffix = Path(video.name).suffix.lower() or ".mp4"
                    source = root / f"upload-{index:03d}{suffix}"
                    source.write_bytes(video.getvalue())
                    source_paths.append(source)

                with st.spinner("Preparing and joining your videos…"):
                    source = source_paths[0] if len(source_paths) == 1 else _combine_videos(source_paths, root)

                command = [
                    sys.executable, "-m", "autocreator", str(source),
                    "--auto-edit", "--whisper-model", model,
                    "--edit-plan-clips", str(clip_count),
                    "--edit-plan-duration", str(target_duration),
                    "--output-dir", str(output),
                ]
                if opening_title.strip():
                    command.extend(["--title", opening_title.strip()])
                if use_visual:
                    command.append("--describe-scenes")
                if use_actions:
                    command.append("--recognize-actions")
                if music is not None:
                    music_path = root / f"music{Path(music.name).suffix.lower()}"
                    music_path.write_bytes(music.getvalue())
                    command.extend(["--music", str(music_path)])

                with st.spinner("Analyzing, selecting clips, and rendering locally… This can take several minutes."):
                    result = subprocess.run(
                        command, capture_output=True, text=True, timeout=60 * 60,
                        env={**os.environ, "PYTHONUNBUFFERED": "1"},
                    )
            except subprocess.TimeoutExpired:
                st.error("Processing exceeded the one-hour safety limit. Try fewer/shorter videos or a smaller Whisper model.")
                st.stop()
            except Exception as exc:
                st.error("AutoCreator could not prepare the uploaded videos.")
                st.code(str(exc)[-8000:])
                st.stop()

            if result.returncode != 0:
                st.error("AutoCreator could not finish these videos.")
                with st.expander("Technical details"):
                    st.code((result.stderr or result.stdout or "No process output")[-12000:])
                st.stop()

            video_path = output / "final-video.mp4"
            if not video_path.is_file():
                st.error("The processing command completed, but no final video was found.")
                st.code(result.stdout[-8000:])
                st.stop()

            st.success("Your first-pass Reel is ready.")
            video_bytes = video_path.read_bytes()
            st.video(video_bytes)
            st.download_button(
                "Download final Reel",
                data=video_bytes,
                file_name="autocreator-reel.mp4",
                mime="video/mp4",
                use_container_width=True,
            )
            plan_path = output / "edit-decision-list.json"
            if plan_path.is_file():
                st.download_button(
                    "Download edit decision list",
                    data=plan_path.read_bytes(),
                    file_name="edit-decision-list.json",
                    mime="application/json",
                )
            with st.expander("Processing log"):
                st.code(result.stdout[-12000:] or "No standard output")
else:
    st.markdown("### How it works")
    st.markdown(
        "1. Select one or more source videos.\n"
        "2. AutoCreator joins them in the selected order.\n"
        "3. It transcribes speech, detects scenes, and ranks candidate moments.\n"
        "4. It assembles, previews, and exports a 9:16 Reel."
    )
    st.warning(
        "This is an experimental first-pass editor. Moment selection is heuristic, "
        "and captions are burned into the exported video and synchronized to selected clips; "
        "review the result before publishing."
    )
