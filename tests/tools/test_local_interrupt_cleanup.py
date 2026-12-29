"""Regression tests for _wait_for_process subprocess cleanup on exception exit.

When the poll loop exits via KeyboardInterrupt or SystemExit (SIGTERM via
cli.py signal handler, SIGINT on the main thread in non-interactive -q mode,
or explicit sys.exit from some caller), the child subprocess must be killed
before the exception propagates — otherwise the local backend's use of
os.setsid leaves an orphan with PPID=1.

The live repro that motivated this: youtab chat -q ... 'sleep 300', SIGTERM
to the python process, sleep 300 survived with PPID=1 for the full 300 s
because _wait_for_process never got to call _kill_process before python
died.  See commit message for full context.
"""
import os
import signal
import subprocess
import threading
import time
from types import SimpleNamespace

import pytest

import psutil
from tools.environments.local import LocalEnvironment


@pytest.fixture(autouse=True)
def _isolate_youtab_home(tmp_path, monkeypatch):
    monkeypatch.setenv("YOUTAB_AGENT_HOME", str(tmp_path))
    (tmp_path / "logs").mkdir(exist_ok=True)


def _pgid_still_alive(pgid: int) -> bool:
    """Return True if any process in the given process group is still alive."""
    try:
        os.killpg(pgid, 0)  # signal 0 = existence check
        return True
    except ProcessLookupError:
        return False


def _process_group_snapshot(pgid: int) -> str:
    """Return a process-table snapshot for diagnostics."""
    return subprocess.run(
        ["ps", "-o", "pid,ppid,pgid,stat,cmd", "-g", str(pgid)],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()


def _wait_for_pgid_exit(pgid: int, timeout: float = 60.0) -> bool:
    """Wait for a process group to disappear under loaded xdist hosts.

    The cleanup chain is: SIGTERM → 3s TimeoutStopSec → SIGKILL → reap.
    Under heavy xdist load (40 parallel workers, 6-shard CI), the full
    sequence can exceed 10s. Default timeout is generous to avoid CI
    flakes; in practice the wait returns in <1s on quiet hosts.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pgid_still_alive(pgid):
            return True
        time.sleep(0.1)
    return not _pgid_still_alive(pgid)


def test_kill_process_uses_cached_pgid_if_wrapper_already_exited(monkeypatch):
    """If the shell wrapper exits before cleanup, still kill its process group.

    Without the cached pgid fallback, ``os.getpgid(proc.pid)`` raises for the
    dead wrapper and cleanup falls back to ``proc.kill()``, which cannot reach
    orphaned grandchildren still running in the original process group.
    """
    env = object.__new__(LocalEnvironment)
    proc = SimpleNamespace(
        pid=12345,
        _youtab_pgid=67890,
        poll=lambda: 0,
        kill=lambda: None,
    )
    killpg_calls = []

    def fake_getpgid(_pid):
        raise ProcessLookupError

    def fake_killpg(pgid, sig):
        killpg_calls.append((pgid, sig))
        if sig == 0:
            raise ProcessLookupError

    monkeypatch.setattr("tools.environments.local._IS_WINDOWS", False)
    monkeypatch.setattr(os, "getpgid", fake_getpgid, raising=False)
    monkeypatch.setattr(os, "killpg", fake_killpg, raising=False)

    env._kill_process(proc)

    assert killpg_calls == [(67890, signal.SIGTERM), (67890, 0)]


def test_interrupt_during_drain_start_cleans_up(monkeypatch):
    env = object.__new__(LocalEnvironment)
    killed = []
    proc = SimpleNamespace(pid=123, stdout=None)

    def interrupted_start(_thread):
        raise KeyboardInterrupt

    monkeypatch.setattr(env, "_kill_process", killed.append)
    monkeypatch.setattr(threading.Thread, "start", interrupted_start)
    with pytest.raises(KeyboardInterrupt):
        env._wait_for_process(proc)
    assert killed == [proc]


def test_windows_cleanup_stops_detached_descendants(monkeypatch):
    env = object.__new__(LocalEnvironment)
    calls = []
    child = SimpleNamespace(is_running=lambda: True, kill=lambda: calls.append("child"))
    gone = SimpleNamespace(is_running=lambda: False, kill=lambda: calls.append("gone"))
    wrapper = SimpleNamespace(children=lambda recursive: [child, gone])
    proc = SimpleNamespace(pid=123, poll=lambda: None, wait=lambda timeout: None)
    monkeypatch.setattr("tools.environments.local._IS_WINDOWS", True)
    monkeypatch.setattr("gateway.status.terminate_pid", lambda pid, force: calls.append(pid))
    monkeypatch.setattr(psutil, "Process", lambda pid: wrapper)
    env._kill_process(proc)
    assert calls == [123, "child"]


def test_wait_for_process_kills_subprocess_on_keyboardinterrupt(tmp_path, monkeypatch):
    """Interrupt the real poll loop and verify the whole child tree exits."""
    env = LocalEnvironment(cwd=str(tmp_path))
    try:
        result_holder = {}
        proc_holder = {}
        started = threading.Event()
        run_bash = env._run_bash

        def track_command(command, **kwargs):
            proc = run_bash(command, **kwargs)
            if "child.pid" in command:
                proc_holder["proc"] = proc
                poll = proc.poll

                def observed_poll():
                    started.set()
                    return poll()

                monkeypatch.setattr(proc, "poll", observed_poll)
            return proc

        monkeypatch.setattr(env, "_run_bash", track_command)

        # Drive execute() on a separate thread so we can SIGNAL-interrupt it
        # via a thread-targeted exception without killing our test process.
        def worker():
            # Spawn a subprocess that will definitely be alive long enough
            # to observe the cleanup, via env.execute(...) — the normal path
            # that goes through _wait_for_process.
            try:
                result_holder["result"] = env.execute(
                    "python -c 'import os, pathlib, time; "
                    "pathlib.Path(\"child.pid\").write_text(str(os.getpid())); "
                    "time.sleep(30)'", timeout=60,
                )
            except BaseException as e:  # noqa: BLE001 — we want to observe it
                result_holder["exception"] = type(e).__name__

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        # Anchor observation to the exact Popen we own. Matching a command
        # line can find the launcher before it has even spawned the sleeper.
        assert started.wait(timeout=20), "command did not start"
        target_pid = proc_holder["proc"].pid
        if os.name == "nt":
            wrapper = psutil.Process(target_pid)
            deadline = time.monotonic() + 10
            marker = tmp_path / "child.pid"
            while True:
                if marker.exists() and (pid := marker.read_text()).isdigit():
                    # By now the intermediate Git Bash process may be gone.
                    # Check the real child's PID independently of the tree.
                    tree = [wrapper, psutil.Process(int(pid))]
                    break
                assert time.monotonic() < deadline, "command child did not start"
                time.sleep(0.02)
        else:
            pgid = os.getpgid(target_pid)
            assert _pgid_still_alive(pgid), "sanity: subprocess should be alive"

        # Now inject a KeyboardInterrupt into the worker thread the same
        # way CPython's signal machinery would.  We use ctypes.PyThreadState_SetAsyncExc
        # which is how signal delivery to non-main threads is simulated.
        import ctypes
        # py-thread-state exception targets need the ident, not the Thread
        tid = t.ident
        assert tid is not None
        # Fire KeyboardInterrupt into the worker thread
        ret = ctypes.pythonapi.PyThreadState_SetAsyncExc(
            ctypes.c_ulong(tid), ctypes.py_object(KeyboardInterrupt),
        )
        assert ret == 1, f"SetAsyncExc returned {ret}, expected 1"

        # Give the worker a moment to: hit the exception at the next poll,
        # run the except-block cleanup (_kill_process), and exit.  Under
        # xdist load the SIGTERM → 3s wait → SIGKILL chain can take longer
        # than 5s before the worker's join() returns; bumped to 15s.
        t.join(timeout=30.0)
        assert not t.is_alive(), "worker didn't exit within 30 s of the interrupt"

        # The critical assertion: the subprocess GROUP must be dead.  Not
        # just the bash wrapper — the 'sleep 30' child too. Under xdist load,
        # process-group disappearance can lag briefly after the worker exits,
        # especially if the process is already dying or waiting to be reaped.
        if os.name == "nt":
            _, survivors = psutil.wait_procs(tree, timeout=5)
            assert not survivors, f"processes survived interrupt: {survivors}"
        else:
            assert _wait_for_pgid_exit(pgid), (
                f"subprocess group {pgid} survived KeyboardInterrupt.\n"
                f"{_process_group_snapshot(pgid)}"
            )
        # And the worker should have observed the KeyboardInterrupt (i.e.
        # it re-raised cleanly, not silently swallowed).
        assert result_holder.get("exception") == "KeyboardInterrupt", (
            f"worker result: {result_holder!r} — expected KeyboardInterrupt "
            f"propagation after cleanup"
        )
    finally:
        try:
            env.cleanup()
        except Exception:
            pass
