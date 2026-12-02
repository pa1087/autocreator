from pathlib import Path

import pytest

from autocreator.probe import probe_video


def test_probe_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        probe_video(tmp_path / "missing.mp4")
