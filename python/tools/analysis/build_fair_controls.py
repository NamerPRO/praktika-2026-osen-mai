#!/usr/bin/env python3
"""Собирает ЧЕСТНЫЕ контроли: тот же payload, но без фикса.

- build/ctrl_this0 : v9 Leaks, но Picker.pick НЕ обращается к catalog (нет this$0).
  Изолирует эффект this$0 при одинаковом payload.
- build/ctrl_queue : v9 Leaks, но потребитель очереди спит 5 мс (старая модель),
  игнорируя consumerMs. Изолирует модель очереди при одинаковом payload.

Классы кладутся в отдельные каталоги; запуск: --classes 'build\\ctrl_this0;build\\classes'.
"""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JAVAC = r"C:\Program Files\Java\jdk-24\bin\javac.exe"
SRC = os.path.join(ROOT, "java", "src", "lab", "appkit", "mech", "Leaks.java")
CLASSES = os.path.join(ROOT, "build", "classes")


def variant(name, old, new):
    src = open(SRC, encoding="utf-8").read()
    if old not in src:
        raise SystemExit("pattern not found for %s: %r" % (name, old))
    out_dir = os.path.join(ROOT, "build", name)
    out_src = os.path.join(out_dir, "lab", "appkit", "mech", "Leaks.java")
    os.makedirs(os.path.dirname(out_src), exist_ok=True)
    open(out_src, "w", encoding="utf-8").write(src.replace(old, new))
    subprocess.run([JAVAC, "-d", out_dir, "-cp", CLASSES, out_src], check=True)


def main():
    variant("ctrl_this0",
            'return "picked-" + id + ":" + (catalog.length & 0x1);',
            'return "picked-" + id;')
    variant("ctrl_queue",
            "Thread.sleep(Math.max(1, consumerMs));",
            "Thread.sleep(5);")
    print("fair controls built: build/ctrl_this0, build/ctrl_queue")


if __name__ == "__main__":
    main()