"""FFmpeg-based vertical video renderer with Pillow-based caption overlays."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Mapping


class RenderError(RuntimeError):
    """Raised when FFmpeg rendering fails."""


_TIMESTAMP = re.compile(
    r"(?P<start>\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*"
    r"(?P<end>\d{2}:\d{2}:\d{2}[,.]\d{3})"
)


def _run(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "")[-3000:]
        raise RenderError(f"FFmpeg failed: {detail}") from exc


def _seconds(timestamp: str) -> float:
    hours, minutes, rest = timestamp.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest)


def read_srt(path: str | Path) -> list[dict[str, object]]:
    """Parse SubRip captions into start/end/text records."""
    content = Path(path).read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", content.strip()) if content.strip() else []
    captions = []
    for block in blocks:
        lines = block.strip().splitlines()
        timing_index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing_index is None:
            continue
        match = _TIMESTAMP.search(lines[timing_index])
        if not match:
            continue
        start, end = _seconds(match.group("start")), _seconds(match.group("end"))
        text = " ".join(line.strip() for line in lines[timing_index + 1:] if line.strip())
        if text and end > start:
            captions.append({"start": start, "end": end, "text": text})
    return captions


def _write_caption_image(text: str, destination: Path) -> None:
    """Create a transparent, high-resolution caption plate without FFmpeg libass."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RenderError(
            'Burned-in captions require Pillow. Install it with: pip install -e ".[ai]"'
        ) from exc

    canvas = Image.new("RGBA", (1080, 180), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font = None
    for candidate in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ):
        try:
            font = ImageFont.truetype(candidate, 40)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    # Wrap to two readable lines, keeping the caption plate within safe margins.
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font, stroke_width=3)[2] > 960:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    lines = lines[:2]
    line_heights = [draw.textbbox((0, 0), line, font=font, stroke_width=3)[3] for line in lines]
    total_height = sum(line_heights) + max(0, len(lines) - 1) * 12
    y = (180 - total_height) // 2
    for line, height in zip(lines, line_heights):
        bounds = draw.textbbox((0, 0), line, font=font, stroke_width=4)
        width = bounds[2] - bounds[0]
        x = (1080 - width) // 2
        draw.text((x, y), line, font=font, fill="white",
                  stroke_width=5, stroke_fill=(0, 0, 0, 235))
        y += height + 12
    canvas.save(destination)



def _has_audio(path: Path) -> bool:
    probe = shutil.which("ffprobe")
    if not probe:
        return True
    result = subprocess.run(
        [probe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    return bool(result.stdout.strip())


def _compact_captions(captions: list[dict[str, object]], max_words: int = 6) -> list[dict[str, object]]:
    """Split long transcript captions into short, evenly timed reading chunks."""
    compact: list[dict[str, object]] = []
    for item in captions:
        words = str(item["text"]).split()
        start, end = float(item["start"]), float(item["end"])
        if len(words) <= max_words:
            compact.append(item)
            continue
        chunks = [words[i:i + max_words] for i in range(0, len(words), max_words)]
        duration = max(0.1, end - start)
        total_words = sum(len(chunk) for chunk in chunks)
        offset = start
        for index, chunk in enumerate(chunks):
            chunk_duration = duration * len(chunk) / total_words
            chunk_end = end if index == len(chunks) - 1 else offset + chunk_duration
            compact.append({"start": offset, "end": chunk_end, "text": " ".join(chunk)})
            offset = chunk_end
    return compact

def _render_with_overlays(
    source_path: Path,
    output_path: Path,
    captions: list[dict[str, object]],
    music: str | Path | None = None,
    title: str | None = None,
) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg was not found. Install FFmpeg and add it to PATH.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    has_audio = _has_audio(source_path)

    with tempfile.TemporaryDirectory(prefix="autocreator-captions-") as temp_dir:
        temp_path = Path(temp_dir)
        command = [ffmpeg, "-y", "-i", str(source_path)]
        if music:
            music_path = Path(music)
            if not music_path.is_file():
                raise FileNotFoundError(f"Music file not found: {music_path}")
            command.extend(["-i", str(music_path)])

        overlays: list[tuple[Path, float, float, str]] = []
        if title:
            title_path = temp_path / "title.png"
            _write_caption_image(title, title_path)
            overlays.append((title_path, 0.0, 5.0, "title"))
        captions = _compact_captions(captions)
        for index, caption in enumerate(captions):
            image_path = temp_path / f"caption-{index:04d}.png"
            _write_caption_image(str(caption["text"]), image_path)
            overlays.append((image_path, float(caption["start"]), float(caption["end"]), "caption"))

        for image_path, _start, _end, _kind in overlays:
            command.extend(["-loop", "1", "-framerate", "1", "-i", str(image_path)])

        filters = ["[0:v]split=2[bgsrc][fgsrc];[bgsrc]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:12,eq=brightness=-0.18:saturation=0.82[bg];[fgsrc]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[base]"]
        previous = "base"
        for index, (_image_path, start, end, _kind) in enumerate(overlays, start=1):
            output_label = f"v{index}"
            y_position = "1660" if _kind == "caption" else "180"
            filters.append(
                f"[{index}:v]format=rgba[ov{index}];"
                f"[{previous}][ov{index}]overlay=(W-w)/2:{y_position}:"
                f"enable='between(t,{start:.3f},{end:.3f})'[{output_label}]"
            )
            previous = output_label

        filters.append(f"[{previous}]null[outv]")
        if has_audio:
            voice_chain = "highpass=f=80,lowpass=f=12000,afftdn=nf=-25,acompressor=threshold=-18dB:ratio=2.5:attack=20:release=250,loudnorm=I=-16:TP=-1.5:LRA=11"
            filters.append(f"[0:a:0]{voice_chain}[voice]")
            if music:
                filters.append("[1:a:0]volume=0.12[musicbg];[voice][musicbg]amix=inputs=2:duration=first:dropout_transition=2[aout]")
            else:
                filters.append("[voice]anull[aout]")
        command.extend(["-filter_complex", ";".join(filters), "-map", "[outv]"])
        if has_audio:
            command.extend(["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"])
        elif music:
            command.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k"])
        else:
            command.extend(["-an"])
        command.extend([
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-shortest", "-movflags", "+faststart", str(output_path),
        ])
        _run(command)
    return output_path


def render_vertical(
    source: str | Path,
    destination: str | Path,
    subtitles: str | Path | None = None,
    music: str | Path | None = None,
    title: str | None = None,
) -> Path:
    source_path, output_path = Path(source), Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source video not found: {source_path}")
    captions = []
    if subtitles:
        subtitle_path = Path(subtitles)
        if not subtitle_path.is_file():
            raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")
        captions = read_srt(subtitle_path)
    if captions or title:
        return _render_with_overlays(source_path, output_path, captions, music, title)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg was not found. Install FFmpeg and add it to PATH.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-y", "-i", str(source_path)]
    if music:
        music_path = Path(music)
        if not music_path.is_file():
            raise FileNotFoundError(f"Music file not found: {music_path}")
        command.extend(["-i", str(music_path)])
    command.extend([
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
    ])
    has_audio = _has_audio(source_path)
    if has_audio:
        voice_chain = "highpass=f=80,lowpass=f=12000,afftdn=nf=-25,acompressor=threshold=-18dB:ratio=2.5:attack=20:release=250,loudnorm=I=-16:TP=-1.5:LRA=11"
        if music:
            command.extend(["-filter_complex", f"[0:a:0]{voice_chain}[voice];[1:a:0]volume=0.12[musicbg];[voice][musicbg]amix=inputs=2:duration=first:dropout_transition=2[aout]", "-map", "0:v:0", "-map", "[aout]"])
        else:
            command.extend(["-map", "0:v:0", "-map", "0:a:0", "-af", voice_chain])
    elif music:
        command.extend(["-map", "0:v:0", "-map", "1:a:0", "-shortest", "-c:a", "aac", "-b:a", "192k"])
    else:
        command.extend(["-map", "0:v:0", "-an"])
    command.extend(["-movflags", "+faststart", str(output_path)])
    _run(command)
    return output_path


def remap_srt_for_edit(
    subtitles: str | Path, source_ranges: list[tuple[float, float]], destination: str | Path
) -> Path:
    """Map source-time captions onto the concatenated EDL timeline."""
    captions = read_srt(subtitles)
    mapped: list[dict[str, object]] = []
    timeline_offset = 0.0
    for source_start, source_end in source_ranges:
        for caption in captions:
            start = max(float(caption["start"]), source_start)
            end = min(float(caption["end"]), source_end)
            if end > start:
                mapped.append({
                    "start": timeline_offset + start - source_start,
                    "end": timeline_offset + end - source_start,
                    "text": caption["text"],
                })
        timeline_offset += source_end - source_start

    def stamp(value: float) -> str:
        millis = max(0, round(value * 1000))
        hours, rem = divmod(millis, 3600000)
        minutes, rem = divmod(rem, 60000)
        seconds, ms = divmod(rem, 1000)
        return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"

    blocks = [
        f"{index}\n{stamp(float(item['start']))} --> {stamp(float(item['end']))}\n{item['text']}"
        for index, item in enumerate(mapped, 1)
    ]
    target = Path(destination)
    target.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return target


def render_edit_decision_list(
    source: str | Path,
    decision_list: str | Path | Mapping[str, object],
    destination: str | Path,
    subtitles: str | Path | None = None,
    music: str | Path | None = None,
    title: str | None = None,
) -> Path:
    """Cut selected source ranges, concatenate them, and render synchronized captions."""
    source_path, output_path = Path(source), Path(destination)
    if not source_path.is_file():
        raise FileNotFoundError(f"Source video not found: {source_path}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RenderError("ffmpeg was not found. Install FFmpeg and add it to PATH.")
    payload = decision_list if isinstance(decision_list, Mapping) else json.loads(
        Path(decision_list).read_text(encoding="utf-8")
    )
    clips = payload.get("clips", [])
    if not clips:
        raise RenderError("The edit decision list contains no clips to render.")
    ranges = []
    for clip in clips:
        start, end = float(clip["source_start_seconds"]), float(clip["source_end_seconds"])
        if start < 0 or end <= start:
            raise RenderError(f"Invalid source range: {start}–{end}")
        ranges.append((start, end))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="autocreator-edit-") as temp_dir:
        temp_path = Path(temp_dir)
        segment_paths = []
        for index, (start, end) in enumerate(ranges, start=1):
            segment_path = temp_path / f"segment-{index:03d}.mp4"
            _run([
                ffmpeg, "-y", "-ss", f"{start:.3f}", "-i", str(source_path),
                "-t", f"{end - start:.3f}",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-map", "0:v:0", "-map", "0:a?",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-avoid_negative_ts", "make_zero", str(segment_path),
            ])
            segment_paths.append(segment_path)
        concat_file = temp_path / "concat.txt"
        concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in segment_paths), encoding="utf-8")
        joined_path = temp_path / "joined.mp4"
        _run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(joined_path)])
        mapped_srt = None
        if subtitles:
            mapped_srt = remap_srt_for_edit(subtitles, ranges, temp_path / "captions-remapped.srt")
        return render_vertical(joined_path, output_path, subtitles=mapped_srt, music=music, title=title)
