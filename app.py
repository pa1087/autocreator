"""Local Streamlit interface for AutoCreator."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import streamlit as st


st.set_page_config(page_title="AutoCreator", page_icon="🎬", layout="wide")
st.title("🎬 AutoCreator")
st.caption("Turn a raw video into a first-pass vertical Reel — processed on your machine.")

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

uploaded = st.file_uploader("Upload a source video", type=["mp4", "mov", "m4v", "mkv", "webm"])
music = st.file_uploader("Optional background music (mixed softly under your voice)", type=["mp3", "wav", "m4a", "aac"])
st.caption("Voice audio is cleaned up and normalized automatically. Captions use short phrases near the lower part of the frame. Use music you own or are licensed to use.")

if uploaded is not None:
    st.write(f"**Selected:** {uploaded.name} · {uploaded.size / (1024 * 1024):.1f} MB")
    if st.button("Create my Reel", type="primary", use_container_width=True):
        suffix = Path(uploaded.name).suffix.lower() or ".mp4"
        with tempfile.TemporaryDirectory(prefix="autocreator-ui-") as workspace:
            root = Path(workspace)
            source = root / f"source{suffix}"
            output = root / "output"
            source.write_bytes(uploaded.getvalue())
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
                try:
                    result = subprocess.run(
                        command, capture_output=True, text=True, timeout=60 * 60,
                        env={**os.environ, "PYTHONUNBUFFERED": "1"},
                    )
                except subprocess.TimeoutExpired:
                    st.error("Processing exceeded the one-hour safety limit. Try a shorter video or a smaller Whisper model.")
                    st.stop()

            if result.returncode != 0:
                st.error("AutoCreator could not finish this video.")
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
        "1. Upload a video.\n"
        "2. AutoCreator transcribes speech and detects scenes locally.\n"
        "3. It ranks candidate moments and assembles a short edit.\n"
        "4. Preview and download the 9:16 result."
    )
    st.warning(
        "This is an experimental first-pass editor. Moment selection is heuristic, "
        "and captions are burned into the exported video and synchronized to selected clips; "
        "review the result before publishing."
    )
