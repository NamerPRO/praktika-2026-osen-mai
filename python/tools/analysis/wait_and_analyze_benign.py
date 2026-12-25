"""Wait for benign_v10a_combined.json, then run analyze_benign.py."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMBINED = ROOT / "runs" / "v10_batches" / "benign_v10a_combined.json"
LOG = ROOT / "reports" / "v10" / "BENIGN-ANALYSIS.log"
DONE = ROOT / "reports" / "v10" / "BENIGN-ANALYSIS.done"
FAIL = ROOT / "reports" / "v10" / "BENIGN-ANALYSIS.failed"

deadline = time.time() + 2 * 3600
with open(LOG, "w", encoding="utf-8") as log:
    log.write("waiting for benign_v10a_combined.json\n")
    log.flush()
    while time.time() < deadline and not COMBINED.exists():
        time.sleep(30)
    if not COMBINED.exists():
        log.write("TIMEOUT waiting for combined.json\n")
        FAIL.write_text("timeout waiting for combined.json\n", encoding="utf-8")
        raise SystemExit(2)
    log.write("combined.json found; running analyze_benign.py\n")
    log.flush()
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "analyze_benign.py")],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    log.write(p.stdout)
    log.write("\n--- stderr ---\n")
    log.write(p.stderr)
    log.flush()
    if p.returncode == 0:
        DONE.write_text("ok\n", encoding="utf-8")
    else:
        FAIL.write_text(f"exit {p.returncode}\n", encoding="utf-8")
