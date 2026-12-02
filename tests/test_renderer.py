from pathlib import Path

import pytest

from autocreator import renderer
from autocreator.renderer import RenderError, render_edit_decision_list


def test_render_edit_decision_list_cuts_concatenates_and_formats(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    commands = []
    concat_contents = []
    monkeypatch.setattr(renderer.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    def capture_command(command):
        commands.append(command)
        if "-f" in command and command[command.index("-f") + 1] == "concat":
            concat_contents.append(Path(command[command.index("-i") + 1]).read_text(encoding="utf-8"))
    monkeypatch.setattr(renderer, "_run", capture_command)
    monkeypatch.setattr(
        renderer, "render_vertical",
        lambda source, destination, subtitles=None, music=None: Path(destination),
    )

    output = render_edit_decision_list(
        source,
        {"clips": [
            {"source_start_seconds": 5, "source_end_seconds": 12},
            {"source_start_seconds": 20, "source_end_seconds": 27.5},
        ]},
        tmp_path / "reel.mp4",
    )

    assert output == tmp_path / "reel.mp4"
    assert len(commands) == 3  # two source cuts and one concat operation
    assert "-t" in commands[0] and "7.000" in commands[0]
    assert "-t" in commands[1] and "7.500" in commands[1]
    assert commands[2][commands[2].index("-f") + 1] == "concat"
    assert len(concat_contents) == 1
    assert concat_contents[0].count("\\n") == 0
    assert concat_contents[0].count("\n") == 2
    assert concat_contents[0].endswith("\n")


def test_render_edit_decision_list_rejects_empty_or_invalid_edl(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    monkeypatch.setattr(renderer.shutil, "which", lambda name: "/usr/bin/ffmpeg")

    with pytest.raises(RenderError, match="no clips"):
        render_edit_decision_list(source, {"clips": []}, tmp_path / "out.mp4")
    with pytest.raises(RenderError, match="Invalid source range"):
        render_edit_decision_list(
            source,
            {"clips": [{"source_start_seconds": 10, "source_end_seconds": 2}]},
            tmp_path / "out.mp4",
        )


def test_render_edit_decision_list_requires_ffmpeg(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    monkeypatch.setattr(renderer.shutil, "which", lambda name: None)

    with pytest.raises(RenderError, match="ffmpeg was not found"):
        render_edit_decision_list(
            source,
            {"clips": [{"source_start_seconds": 0, "source_end_seconds": 5}]},
            tmp_path / "out.mp4",
        )


def test_render_vertical_escapes_subtitle_filter_path(tmp_path, monkeypatch) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    subtitle = tmp_path / "captions with,comma.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
    commands = []
    monkeypatch.setattr(renderer.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(renderer, "supports_subtitle_burn_in", lambda: True)
    monkeypatch.setattr(renderer, "_run", lambda command: commands.append(command))

    renderer.render_vertical(source, tmp_path / "out.mp4", subtitles=subtitle)

    filter_value = commands[0][commands[0].index("-vf") + 1]
    assert "subtitles=filename=" in filter_value
    assert r"\ " in filter_value
    assert r"\," in filter_value
    assert "'" not in filter_value


def test_render_vertical_skips_burn_in_when_filter_missing(tmp_path, monkeypatch, capsys) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    subtitle = tmp_path / "captions.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
    commands = []
    monkeypatch.setattr(renderer.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(renderer, "supports_subtitle_burn_in", lambda: False)
    monkeypatch.setattr(renderer, "_run", lambda command: commands.append(command))

    renderer.render_vertical(source, tmp_path / "out.mp4", subtitles=subtitle)

    assert len(commands) == 1
    assert "subtitles" not in commands[0][commands[0].index("-vf") + 1]
    assert "without burned-in captions" in capsys.readouterr().out
