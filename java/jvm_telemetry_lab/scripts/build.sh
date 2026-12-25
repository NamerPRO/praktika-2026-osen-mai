#!/usr/bin/env bash
# Компиляция всех Java-исходников стенда (через Gradle, с 25.11.2026).
#
# Использование:
#   scripts/build.sh             # обычная сборка (gradle classes)
#   scripts/build.sh --clean     # gradle clean classes (стирает ВЕСЬ build/)
#
# Классы по-прежнему ложатся в build/classes (destinationDirectory
# в build.gradle), поэтому `java -cp build/classes ...` не меняется.
# Версию Gradle фиксирует обёртка ./gradlew; если её нет — gradle из PATH.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"

CLEAN=0
for arg in "$@"; do
    case "$arg" in
        --clean|-Clean|-c) CLEAN=1 ;;
        *) echo "[build] неизвестный аргумент: $arg" >&2 ;;
    esac
done

if [ -x "$ROOT/gradlew" ]; then
    GRADLE="$ROOT/gradlew"
else
    GRADLE="${GRADLE:-gradle}"
fi

echo "[build] Gradle: $GRADLE"

if [ "$CLEAN" -eq 1 ]; then
    "$GRADLE" -p "$ROOT" --console=plain clean classes
else
    "$GRADLE" -p "$ROOT" --console=plain classes
fi

CLASSES="$(find "$ROOT/build/classes" -name '*.class' 2>/dev/null | wc -l | tr -d ' ')"
if [ "$CLASSES" -eq 0 ]; then
    echo "[build] ОШИБКА: build/classes пуст после сборки" >&2
    exit 1
fi

echo "[build] OK: классов = $CLASSES"