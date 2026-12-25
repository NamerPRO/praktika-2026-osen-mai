#!/usr/bin/env bash
# Сборка Java-исходников стенда и запуск unit-тестов JUnit 5.
# Требования: JDK 21+ (javac/java в PATH), JUnit console standalone в build/testlibs/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="$ROOT/java/src"
TEST_DIR="$ROOT/java/test"
OUT_DIR="$ROOT/build/classes"
TEST_OUT="$ROOT/build/test-classes"
JUNIT_JAR="$ROOT/build/testlibs/junit-platform-console-standalone-1.11.4.jar"

for p in "$SRC_DIR" "$TEST_DIR"; do
    [[ -d "$p" ]] || { echo "Не найден каталог исходников: $p" >&2; exit 1; }
done
[[ -f "$JUNIT_JAR" ]] || { echo "Не найден JUnit: $JUNIT_JAR" >&2; exit 1; }

echo "== javac: основной код =="
mkdir -p "$OUT_DIR"
find "$SRC_DIR" -name '*.java' > "$ROOT/build/main-sources.txt"
echo "   файлов: $(wc -l < "$ROOT/build/main-sources.txt")"
javac -encoding UTF-8 -d "$OUT_DIR" "@$ROOT/build/main-sources.txt"

echo "== javac: тесты =="
mkdir -p "$TEST_OUT"
find "$TEST_DIR" -name '*.java' > "$ROOT/build/test-sources.txt"
echo "   файлов: $(wc -l < "$ROOT/build/test-sources.txt")"
javac -encoding UTF-8 -d "$TEST_OUT" -cp "$OUT_DIR:$JUNIT_JAR" "@$ROOT/build/test-sources.txt"

echo "== JUnit 5 =="
java -jar "$JUNIT_JAR" execute \
    --class-path "$OUT_DIR:$TEST_OUT" \
    --scan-class-path "$TEST_OUT" \
    --disable-banner \
    --details=summary

echo
echo "Java-тесты: УСПЕХ"