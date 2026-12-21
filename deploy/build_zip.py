"""Build pipboy-os.zip for SD card deployment. Run from any machine."""

import zipfile
import sys
from pathlib import Path

PROJECT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "pipboy-os.zip"
EXCLUDE = {".venv", "__pycache__", ".pytest_cache", "deploy", ".git"}
EXCLUDE_EXT = {".pyc", ".pyo"}

count = 0
with zipfile.ZipFile(str(OUT), "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for f in sorted(PROJECT.rglob("*")):
        if not f.is_file():
            continue
        if any(p in EXCLUDE for p in f.parts):
            continue
        if f.suffix in EXCLUDE_EXT:
            continue
        rel = f.relative_to(PROJECT)
        arcname = f"pipboy-os/{rel.as_posix()}"
        zf.write(str(f), arcname)
        count += 1
        print(f"  + {arcname}", end="\r")

size_mb = OUT.stat().st_size / 1024 / 1024
print(f"\nPackaged {count} files → {OUT.name} ({size_mb:.1f} MB)")
print(f"Copy {OUT.name} to your SD card boot partition (e.g. D:\\)")
