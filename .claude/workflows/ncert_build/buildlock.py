"""Run one command while holding a machine-wide build lock, so chapter builds never overlap.

    python buildlock.py <cmd> [args...]

The lock is a file created exclusively (pid + start time inside). The holder touches it every
HEARTBEAT_S while its command runs, so a lock whose file has not been touched for STALE_S belongs
to a killed run and is removed. (Without the heartbeat a build longer than STALE_S lost its lock
to a waiter mid-run: CHE11O-ch12's 80-minute builds, 2026-11-19, ran unlocked beside peer jobs.)
The lock is released when the command ends -- only if it is still this run's lock.
"""
import os
import random
import subprocess
import sys
import tempfile
import threading
import time

LOCK = "C:/Users/vitth/AppData/Local/Temp/ncert_build.lock"   # fixed: shared with peer sessions
STALE_S = 10 * 60      # no heartbeat for this long = the holder is dead
HEARTBEAT_S = 60


def _holder_alive():
    """True if the process named in the lock is still running (False if gone, None if unknown).
    The heartbeat alone misreads a SLEEPING machine: no beat runs while the PC sleeps, so on wake
    a waiter took a live 80-minute build's lock as stale (CHE11O-ch12, 2026-11-19 ~21:00)."""
    try:
        with open(LOCK, encoding="utf-8", errors="replace") as f:
            pid = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259          # STILL_ACTIVE
    except Exception:                                   # noqa: BLE001
        return None


def acquire():
    """Take the lock; return the token written into it (identifies this run's lock)."""
    waited = 0
    while True:
        try:
            token = f"{os.getpid()} {time.time():.0f} {' '.join(sys.argv[1:])[:300]}"
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, token.encode())
            os.close(fd)
            if waited:
                print(f"[buildlock] acquired after {waited}s", flush=True)
            return token
        except FileExistsError:
            try:
                if (time.time() - os.path.getmtime(LOCK) > STALE_S
                        and _holder_alive() is not True):
                    os.remove(LOCK)
                    print("[buildlock] removed stale lock", flush=True)
                    continue
            except OSError:
                continue
            # A FIXED 10 s poll starves a waiter: every waiter keeps its phase, and the one whose
            # poll always falls just after the others' never wins a freed lock (CHE11O-ch04's
            # passages build waited 2.5 h on 2026-11-18 while ~30 later builds ran). Jitter
            # reshuffles the order every time.
            pause = random.uniform(3, 12)
            time.sleep(pause)
            waited += int(round(pause))


def _ours(token):
    try:
        with open(LOCK, encoding="utf-8", errors="replace") as f:
            return f.read() == token
    except OSError:
        return False


def _heartbeat(token, stop):
    while not stop.wait(HEARTBEAT_S):
        if _ours(token):
            try:
                os.utime(LOCK)
            except OSError:
                pass


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: buildlock.py <cmd> [args...]")
    token = acquire()
    stop = threading.Event()
    threading.Thread(target=_heartbeat, args=(token, stop), daemon=True).start()
    try:
        r = subprocess.run(sys.argv[1:])
    finally:
        stop.set()
        if _ours(token):
            try:
                os.remove(LOCK)
            except OSError:
                pass
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
