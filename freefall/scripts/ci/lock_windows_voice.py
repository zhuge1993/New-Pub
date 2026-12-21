"""Lock only added speech wheels using their official exact PyPI releases."""
import importlib.util
import json
from pathlib import Path
import re
import urllib.request

root = Path(__file__).resolve().parents[2]
loader = importlib.util.spec_from_file_location("_freefall_lock", root / "scripts/dmg_brain.py")
tool = importlib.util.module_from_spec(loader)
loader.loader.exec_module(tool)
lock = root / "scripts/brain-lock-windows.txt"
original = lock.read_text(encoding="utf-8")
prior = tool.parse_lock(original)
pins = tool.target_pins("windows", root)
if any(pins.get(name) != value[0] for name, value in prior.items()):
    raise SystemExit("Existing Windows pins changed")
rows = []
for name in sorted(pins.keys() - prior.keys()):
    version = pins[name]
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    with urllib.request.urlopen(url, timeout=30) as response:
        if response.geturl() != url:
            raise SystemExit("Unexpected index redirect")
        info = json.load(response)
    if info["info"]["version"] != version:
        raise SystemExit(f"Missing exact pin: {name}")
    hashes = sorted({x["digests"]["sha256"] for x in info["urls"]
                     if x["filename"].endswith(("-win_amd64.whl", "-any.whl")) and not x.get("yanked")})
    if not hashes or any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes):
        raise SystemExit(f"No Windows or universal wheel hashes: {name}=={version}")
    continuation = " " + chr(92) + "\n    "
    rows.append(continuation.join([f"{name}=={version}", *[f"--hash=sha256:{h}" for h in hashes]]))
lock.write_text(original.rstrip() + "\n\n" + "\n".join(rows) + "\n", encoding="utf-8")
tool.check_target_lock("windows", root)
