"""Regression checks for manual recovery points during an automatic schedule poll."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, get_ident

import pytest

from pilot import dr_archive as archive
from pilot import net_hub as hub
from tests.hub_process import local


@pytest.mark.parametrize("elapsed", [3, 60], ids=["idle", "due"])
def test_manual_snapshot_during_schedule_read(tmp_path, monkeypatch, elapsed):
    home, vault, key = tmp_path / "hub", tmp_path / "vault", tmp_path / "key"
    local(home)
    archive.configure(home, vault, key, interval=60)
    first = archive.backup(home)
    monkeypatch.setattr(hub, "seconds", lambda: first["attempted"] + elapsed)
    reader, resume = Event(), Event()
    operator = get_ident()
    read_state = archive._state

    def pause_after_read(folder, config):
        state = read_state(folder, config)
        if get_ident() != operator and not reader.is_set():
            reader.set()
            assert resume.wait(30)
        return state

    # Interleave a real manual backup after the worker reads the schedule.
    # If the old schedule was due, it is now stale and must be checked again.
    monkeypatch.setattr(archive, "_state", pause_after_read)
    with ThreadPoolExecutor(max_workers=1) as pool:
        poll = pool.submit(archive.tick, home)
        try:
            assert reader.wait(30)
            final = archive.backup(home)
        finally:
            resume.set()
        assert not poll.result(timeout=30)["created"]
    assert final["created"] and final["sequence"] == 2
    assert archive.status(home)["archive"] == final["archive"]
    assert archive.verify(vault / final["archive"], key)["verified"]
    assert len([p for p in vault.iterdir() if p.is_dir()]) == 2
