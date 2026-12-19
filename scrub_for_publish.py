"""Copy this study to ../../publish/groundhog-day-study2 with local paths and user names removed.
Nothing is pushed anywhere; publishing needs Gian's go-ahead."""
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "publish" / HERE.name
PATS = [(re.compile(r"[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)<user>", re.I), "<HOME>"), (re.compile(r"<HOME>"), "<HOME>"),
        (re.compile(r"<user>|<user>", re.I), "<user>"), (re.compile(r"[A-Za-z]:(?:\\\\|\\|/)aixcx", re.I), "<WORK>")]
# keep OUT (it holds the public repo's .git and README); files are overwritten in place
n = 0
for p in HERE.rglob("*"):
    if p.is_dir() or p.suffix in (".pyc",) or "__pycache__" in p.parts:
        continue
    q = OUT / p.relative_to(HERE)
    q.parent.mkdir(parents=True, exist_ok=True)
    try:
        t = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        shutil.copy2(p, q)
        continue
    for rx, rep in PATS:
        t = rx.sub(rep, t)
    q.write_text(t, encoding="utf-8")
    n += 1
print(f"{n} text files written to {OUT}")
