import os

import pytest

from backchannel.cli import main


def test_run_files_are_owner_only(tmp_path):
    before = os.umask(0o022)
    try:
        with pytest.raises(SystemExit):
            main(["--help"])
        folder = tmp_path / "run"
        folder.mkdir()
        file = folder / "log.jsonl"
        file.write_text("resume")
        assert folder.stat().st_mode & 0o777 == 0o700
        assert file.stat().st_mode & 0o777 == 0o600
    finally:
        os.umask(before)
