"""Tests for utils.atomic_json_write — crash-safe JSON file writes."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from utils import atomic_json_write


class TestAtomicJsonWrite:
    """Core atomic write behavior."""







    def test_cleans_up_temp_file_on_baseexception(self, tmp_path):
        class SimulatedAbort(BaseException):
            pass

        target = tmp_path / "data.json"
        original = {"preserved": True}
        target.write_text(json.dumps(original), encoding="utf-8")

        with patch("utils.json.dump", side_effect=SimulatedAbort):
            with pytest.raises(SimulatedAbort):
                atomic_json_write(target, {"new": True})

        tmp_files = [f for f in tmp_path.iterdir() if ".tmp" in f.name]
        assert len(tmp_files) == 0
        assert json.loads(target.read_text(encoding="utf-8")) == original




    def test_mode_does_not_crash_without_fchmod(self, tmp_path):
        """Regression: os.fchmod is Unix-only and absent on Windows. Passing a
        mode must not raise AttributeError when fchmod is unavailable.

        Simulates the Windows os module by removing fchmod from the namespace.
        Previously this crashed in `youtab memory setup` while saving the
        Hindsight config with mode=0o600 (GitHub: Windows setup traceback).
        """
        import utils

        target = tmp_path / "secret.json"
        no_fchmod = {k: getattr(os, k) for k in dir(os) if k != "fchmod"}
        fake_os = type("FakeOs", (), no_fchmod)
        assert not hasattr(fake_os, "fchmod")

        with patch.object(utils, "os", fake_os):
            atomic_json_write(target, {"api_key": "secret"}, mode=0o600)

        assert json.loads(target.read_text(encoding="utf-8")) == {"api_key": "secret"}


    @pytest.mark.parametrize("winerror", [5, 32, 33])
    def test_transient_windows_contention_retries_rename(self, tmp_path, winerror):
        target = tmp_path / "state.json"
        target.write_text("{}", encoding="utf-8")
        replace = os.replace
        busy = PermissionError("busy")
        busy.winerror = winerror

        def contend(src, dst):
            assert target.read_text(encoding="utf-8") == "{}"
            if rename.call_count == 1:
                raise busy
            return replace(src, dst)

        with patch("utils.os.replace", side_effect=contend) as rename:
            atomic_json_write(target, {"saved": True})
        assert rename.call_count == 2
        assert json.loads(target.read_text(encoding="utf-8")) == {"saved": True}

    @pytest.mark.parametrize("winerror, attempts", [(5, 6), (None, 1)])
    def test_persistent_denial_preserves_original(self, tmp_path, winerror, attempts):
        target = tmp_path / "state.json"
        target.write_text("{}", encoding="utf-8")
        before = set(tmp_path.iterdir())
        denied = PermissionError("denied")
        denied.winerror = winerror
        with patch("utils.os.replace", side_effect=denied) as rename:
            with pytest.raises(PermissionError):
                atomic_json_write(target, {"saved": True})
        assert rename.call_count == attempts
        assert target.read_text(encoding="utf-8") == "{}"
        assert set(tmp_path.iterdir()) == before

    def test_concurrent_writes_dont_corrupt(self, tmp_path):
        """Multiple rapid writes should each produce valid JSON."""
        import threading

        target = tmp_path / "concurrent.json"
        errors = []

        def writer(n):
            try:
                atomic_json_write(target, {"writer": n, "data": list(range(100))})
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        # File should contain valid JSON from one of the writers
        result = json.loads(target.read_text(encoding="utf-8"))
        assert "writer" in result
        assert len(result["data"]) == 100
