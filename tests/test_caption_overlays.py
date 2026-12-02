from autocreator.renderer import read_srt, remap_srt_for_edit


def test_read_srt_parses_caption_segments(tmp_path):
    source = tmp_path / "captions.srt"
    source.write_text(
        "1\\n00:00:02,000 --> 00:00:04,500\\nHello there\\n\\n"
        "2\\n00:00:05,000 --> 00:00:06,000\\nHow are you?\\n",
        encoding="utf-8",
    )
    assert read_srt(source) == [
        {"start": 2.0, "end": 4.5, "text": "Hello there"},
        {"start": 5.0, "end": 6.0, "text": "How are you?"},
    ]


def test_remap_srt_to_concatenated_edit_timeline(tmp_path):
    source = tmp_path / "captions.srt"
    source.write_text(
        "1\\n00:00:04,000 --> 00:00:07,000\\nFirst clip\\n\\n"
        "2\\n00:00:20,000 --> 00:00:24,000\\nSecond clip\\n",
        encoding="utf-8",
    )
    output = remap_srt_for_edit(source, [(5, 10), (20, 25)], tmp_path / "mapped.srt")
    assert output.read_text(encoding="utf-8") == (
        "1\\n00:00:00,000 --> 00:00:02,000\\nFirst clip\\n\\n"
        "2\\n00:00:05,000 --> 00:00:09,000\\nSecond clip\\n"
    )
