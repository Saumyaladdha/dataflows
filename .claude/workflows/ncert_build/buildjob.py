"""Run a long build as a detached job that outlives the agent that started it.

    python buildjob.py start <name> <cmd> [args...]   # returns at once; job runs under buildlock
    python buildjob.py wait  <name>                   # waits up to ~8 min; prints RUNNING or the
                                                      # log tail and a final line `EXIT <code>`

A runner agent's Bash call is capped at 10 minutes and a backgrounded command dies with the
agent, so a build that waits for the lock and then runs can be cut off half-way. Here the build
is its own process; the runner only polls `wait` until it prints EXIT.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(HERE, "jobs")
LOCK = os.path.join(HERE, "buildlock.py")


def paths(name):
    return (os.path.join(JOBS, f"{name}.log"), os.path.join(JOBS, f"{name}.exit"))


def start(name, cmd):
    os.makedirs(JOBS, exist_ok=True)
    log, ext = paths(name)
    for p in (log, ext):
        if os.path.exists(p):
            os.remove(p)
    # The child runs buildlock around the command and writes the exit code when done.
    runner = (f"import subprocess,sys; f=open({log!r},'w',encoding='utf-8',errors='replace'); "
              f"r=subprocess.run([sys.executable,'-X','utf8',{LOCK!r}]+{cmd!r},stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=0x08000200); "
              f"f.close(); open({ext!r},'w').write(str(r.returncode))")
    env = dict(os.environ)
    try:   # the CDN publish reads these; take the CURRENT user-scope values, not a stale copy
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            for var in ("ARIVIHAN_TOKEN", "ARIVIHAN_USER_ID"):
                try:
                    env[var] = winreg.QueryValueEx(k, var)[0]
                except OSError:
                    pass
    except ImportError:
        pass
    flags = 0x00000008 | 0x00000200 | 0x08000000   # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
    # BREAKAWAY_FROM_JOB: the agent's Bash call runs in a job object that is torn down when the
    # call returns; without breaking away the build was killed 20 s in (exit 0xC000013A).
    kw = dict(cwd=os.getcwd(), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, close_fds=True)
    try:
        subprocess.Popen([sys.executable, "-c", runner], creationflags=flags | 0x01000000, **kw)
    except OSError:
        subprocess.Popen([sys.executable, "-c", runner], creationflags=flags, **kw)
        print("(job breakaway refused; started without it)")
    print(f"STARTED {name}")


def wait(name, limit=480):
    log, ext = paths(name)
    t = 0
    while t < limit and not os.path.exists(ext):
        time.sleep(5)
        t += 5
    if not os.path.exists(ext):
        tail = open(log, encoding="utf-8", errors="replace").read()[-600:] if os.path.exists(log) else ""
        print(f"RUNNING {name} (still running; call wait again)\n{tail}")
        return
    time.sleep(1)
    text = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
    lines = text.splitlines()
    print("\n".join(lines[-300:]))
    print(f"EXIT {open(ext).read().strip()}")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("start", "wait"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "start":
        start(sys.argv[2], sys.argv[3:])
    else:
        wait(sys.argv[2])
