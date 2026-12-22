"""Copy this follow-up into a checkout of the public repo, with local paths and user names removed.
  python scrub_for_publish.py <checkout>/groundhog-day-56
Nothing is pushed; publishing needs Gian's go-ahead."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
PATS = [(re.compile(r"[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)<user>", re.I), "<HOME>"), (re.compile(r"<HOME>"), "<HOME>"),
        (re.compile(r"<user>|<user>", re.I), "<user>")]
SKIP = {"X-POST-DRAFT.md"}  # a draft, not data
n = changed = 0
for rel in subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "."], cwd=HERE, capture_output=True,
                          check=True).stdout.decode().split("\0"):
    if not rel or rel in SKIP:
        continue
    t = (HERE / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")  # every file here is text; stop if one isn't
    s = t
    for rx, rep in PATS:
        s = rx.sub(rep, s)
    q = OUT / rel
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_bytes(s.encode("utf-8"))
    n += 1
    changed += s != t
print(f"{n} files written, {changed} of them scrubbed")
