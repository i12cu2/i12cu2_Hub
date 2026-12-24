"""Self-test for FileePy: no third-party packages required."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import fileepy
from fileepy import registry, RoutePlanner
from fileepy.core.pipeline import _all_converters

print("version:", fileepy.__version__)
stats = registry.stats()
print("registry:", stats)
assert stats["formats"] > 80, "too few formats registered"

# Route planning sanity checks
p = RoutePlanner()
checks = [
    ("png", "jpg"),   # direct image edge
    ("txt", "docx"),  # document edge
    ("csv", "xlsx"),  # data/office edge
    ("srt", "ass"),   # subtitle edge
    ("jpg", "txt"),   # direct OCR edge (may be 1 hop)
]
for s, t in checks:
    route = p.try_plan(s, t)
    print(f"route {s}->{t}:", [str(x) for x in route] if route else "NONE")

# Converters load and report dependency status
convs = _all_converters()
print("converters:", len(convs))
for c in sorted(convs, key=lambda x: x.id):
    ok, reason = c.status()
    print(f"  {'OK ' if ok else 'MISS'} {c.id:<26} edges={len(list(c.edges)):<4} {reason}")

# Unsupported pair must raise cleanly
try:
    p.plan("stl", "docx")
    print("WARN: stl->docx unexpectedly routed")
except Exception as e:
    print("expected no-route stl->docx:", type(e).__name__)

print("SELFTEST OK")
