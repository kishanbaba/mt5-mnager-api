"""Cross-thread and cross-process Windows file locking utilities."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

if os.name == "nt":
    import msvcrt


class FileLockManager:
    """Provides re-entrant thread + OS advisory file locks via .lock sidecars."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._thread_locks: dict[Path, threading.RLock] = {}
        self._depths: dict[Path, int] = {}

    def _get_rlock(self, lock_path: Path) -> threading.RLock:
        with self._guard:
            lock = self._thread_locks.get(lock_path)
            if lock is None:
                lock = threading.RLock()
                self._thread_locks[lock_path] = lock
            return lock

    @contextmanager
    def acquire(self, target_path: Path, timeout_s: float = 10.0) -> Iterator[None]:
        """Acquire both an in-process RLock and an OS-level lock on target_path.lock."""
        lock_path = target_path.with_name(f"{target_path.name}.lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        rlock = self._get_rlock(lock_path)
        if not rlock.acquire(timeout=timeout_s):
            raise TimeoutError(f"Timed out acquiring thread lock for {target_path}")

        fd: int | None = None
        is_outer = False
        try:
            with self._guard:
                depth = self._depths.get(lock_path, 0)
                if depth == 0:
                    is_outer = True
                self._depths[lock_path] = depth + 1

            if is_outer:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
                deadline = time.monotonic() + timeout_s
                while True:
                    try:
                        if os.name == "nt":
                            os.lseek(fd, 0, os.SEEK_SET)
                            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        break
                    except OSError as exc:
                        if time.monotonic() >= deadline:
                            raise TimeoutError(f"Timed out acquiring OS file lock for {target_path}") from exc
                        time.sleep(0.02)
            yield
        finally:
            with self._guard:
                self._depths[lock_path] = max(0, self._depths.get(lock_path, 1) - 1)
            if fd is not None:
                try:
                    if os.name == "nt":
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
                os.close(fd)
            rlock.release()
