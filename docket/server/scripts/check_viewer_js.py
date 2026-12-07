import re
import subprocess
import sys
from pathlib import Path

VIEWER = Path("app/static/viewer.html")
TMP = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("viewer_scripts.js")

html = VIEWER.read_text(encoding="utf-8")
scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S | re.I)
joined = "\n;\n".join(scripts)
TMP.write_text(joined, encoding="utf-8")
print(f"extracted {len(scripts)} inline script block(s) -> {TMP} ({len(joined)} chars)")

controls = [
    "eval-run-det", "eval-run-ragas", "runs-refresh", "runs-live-toggle",
    "runs-demo-rbi", "corpus-filter", "ledger-refresh",
    "run-approve-btn", "run-reject-btn", "promote-run-btn", "runs-pack-filter",
    "debug-verify", "debug-export", "pack-btn",
]
missing_listener = []
for c in controls:
    in_js = f'"{c}"' in joined or f"'{c}'" in joined or f'"#{c}"' in joined or f"'#{c}'" in joined
    if not in_js:
        missing_listener.append(c)
    if f'id="{c}"' not in html:
        print("  !! id missing in HTML:", c)
print("controls without a JS reference:", missing_listener or "none")

rc = subprocess.run(["node", "--check", str(TMP)], capture_output=True, text=True)
print("node --check rc:", rc.returncode)
if rc.returncode != 0:
    print(rc.stdout[-2000:])
    print(rc.stderr[-2000:])
