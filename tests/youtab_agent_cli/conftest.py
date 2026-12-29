"""Fixtures shared across youtab_agent_cli kanban tests."""

from __future__ import annotations

import os
import stat

import pytest


@pytest.fixture
def assert_private_file():
    def check(path):
        if os.name != "nt":
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
            return

        import ntsecuritycon
        import win32api
        import win32con
        import win32security as security

        token = security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        sid = security.GetTokenInformation(token, security.TokenUser)[0]
        desc = security.GetFileSecurity(
            str(path), security.DACL_SECURITY_INFORMATION | security.OWNER_SECURITY_INFORMATION
        )
        assert desc.GetSecurityDescriptorOwner() == sid
        assert desc.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED
        acl = desc.GetSecurityDescriptorDacl()
        assert acl is not None
        allowed = set()
        for i in range(acl.GetAceCount()):
            (kind, flags), mask, principal = acl.GetAce(i)
            assert kind == security.ACCESS_ALLOWED_ACE_TYPE and flags == 0
            assert mask & ntsecuritycon.FILE_READ_DATA and mask & ntsecuritycon.FILE_WRITE_DATA
            allowed.add(security.ConvertSidToStringSid(principal))
        assert allowed == {security.ConvertSidToStringSid(sid), "S-1-5-18"}

    return check


@pytest.fixture
def isolated_update_processes(monkeypatch):
    """Keep simulated updates away from real processes and dashboard assets."""
    from youtab_agent_cli import main
    monkeypatch.setattr(main, "_pause_windows_gateways_for_update", lambda: [])
    monkeypatch.setattr(main, "_detect_venv_python_processes", lambda: [])
    # The Vite builder uses Popen, outside the update tests' subprocess.run
    # mocks. A real build clears web_dist while parallel router tests import it.
    # The WSL build-selection case supplies its own stale-build fixture.
    monkeypatch.setattr(main, "_web_ui_build_needed", lambda web_dir: False)


@pytest.fixture
def all_assignees_spawnable(monkeypatch):
    """Pretend every assignee maps to a real Youtab profile.

    Most dispatcher tests use synthetic assignees ("alice", "bob") that
    don't correspond to actual profile directories on disk. Without this
    patch, the dispatcher's profile-exists guard (PR #20105) routes
    those tasks into ``skipped_nonspawnable`` instead of spawning, which
    would break tests that assert spawn behavior.
    """
    from youtab_agent_cli import profiles
    monkeypatch.setattr(profiles, "profile_exists", lambda name: True)


@pytest.fixture(autouse=True)
def _suppress_concurrent_youtab_gate(request, monkeypatch):
    """Default ``_detect_concurrent_youtab_instances`` to ``[]`` for every test.

    The Windows update path now refuses to proceed when another
    ``youtab.exe`` is detected (issue #26670). On a developer's Windows
    machine running the test suite via ``youtab`` itself, this would
    flag the running agent as a concurrent instance and abort every
    ``cmd_update`` test. Tests that want to exercise the gate explicitly
    re-patch ``_detect_concurrent_youtab_instances`` with their own
    return value — autouse here gives a clean default without touching
    the rest of the suite.

    Tests that need to call the REAL function (e.g. unit tests for the
    helper itself) opt out with ``@pytest.mark.real_concurrent_gate``.
    """
    if request.node.get_closest_marker("real_concurrent_gate"):
        return
    try:
        from youtab_agent_cli import main as _cli_main
    except Exception:
        return
    # raising=False: under pytest's per-test spawn isolation, a concurrent
    # xdist worker importing a module that transitively touches youtab_agent_cli.main
    # can briefly expose a partially-initialized module object here — one where
    # _detect_concurrent_youtab_instances isn't defined yet. A bare setattr
    # would raise AttributeError and error the (unrelated) test. The attribute
    # always exists once main.py finishes importing, so a no-op when it's
    # transiently absent is the correct, race-free default.
    monkeypatch.setattr(
        _cli_main,
        "_detect_concurrent_youtab_instances",
        lambda *_a, **_k: [],
        raising=False,
    )
