"""Give the precached files in a release a shared revision."""

import hashlib
from pathlib import Path
import re

PUBLIC = Path(__file__).resolve().parents[1] / "public"
worker = PUBLIC / "sw.js"
source = worker.read_text(encoding="utf-8")
files = re.findall(r'"\./([^"]+)"', source.split("const assetURLs")[0])
digest = hashlib.sha256()
for name in sorted(files):
    digest.update(name.encode("utf-8"))
    digest.update(b"\0")
    digest.update((PUBLIC / name).read_bytes())

revision = digest.hexdigest()[:12]
source, count = re.subn(r'const RELEASE = "[a-z0-9]+";', f'const RELEASE = "{revision}";', source)
if count != 1:
    raise ValueError("Could not find the service worker release revision.")
worker.write_text(source, encoding="utf-8")
print(revision)
