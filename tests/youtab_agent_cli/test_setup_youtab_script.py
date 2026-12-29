from pathlib import Path
import subprocess


REPO_ROOT = Path(__file__).resolve().parents[2]
SETUP_SCRIPT = REPO_ROOT / "setup-youtab.sh"


def test_setup_youtab_script_is_valid_shell():
    from tools.environments.local import _find_bash
    result = subprocess.run([_find_bash(), "-n", SETUP_SCRIPT.as_posix()], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_setup_youtab_script_has_termux_path():
    content = SETUP_SCRIPT.read_text(encoding="utf-8")

    assert "is_termux()" in content
    assert ".[termux]" in content
    assert "constraints-termux.txt" in content
    assert "$PREFIX/bin" in content
