#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detached launcher for orchestrate_full.py.

Starts orchestrate_full.py with CREATE_NEW_PROCESS_GROUP|DETACHED_PROCESS,
stdout+stderr redirected to full_orchestrator.log, writes orchestrator.pid.
Refuses to start a second orchestrator if the PID in orchestrator.pid is alive.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOG = HERE / "full_orchestrator.log"
PIDFILE = HERE / "orchestrator.pid"
ERRLOG = HERE / "full_orchestrator.err.log"


def pid_alive(pid):
    if pid <= 0:
        return False
    if os.name == "nt":
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId={pid}'; if($p){{$p.CommandLine}}"],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        return "orchestrate_full.py" in (r.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def main():
    if PIDFILE.exists():
        try:
            old = int(PIDFILE.read_text(encoding="utf-8").strip())
        except Exception:
            old = -1
        if old > 0 and pid_alive(old):
            print(f"ALREADY_RUNNING pid={old}")
            return 2
    logf = open(LOG, "wb")
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    cmd = [sys.executable, "-X", "utf8", str(HERE / "orchestrate_full.py")]
    p = subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                         stdout=logf, stderr=subprocess.STDOUT,
                         creationflags=flags, close_fds=True)
    PIDFILE.write_text(str(p.pid), encoding="utf-8")
    logf.close()
    print(f"LAUNCHED pid={p.pid} log={LOG}")


if __name__ == "__main__":
    main()
