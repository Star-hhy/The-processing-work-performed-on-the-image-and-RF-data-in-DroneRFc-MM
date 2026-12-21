"""Verify the downloaded DroneRFc-MM full-frame data with Python's standard library."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
EXPECTED = {"frames": 2799, "supplement": 202, "spectra": 2799, "labels": 2799, "metadata": 12}


def main():
    manifest = (ROOT / "data.sha256").read_text(encoding="ascii").splitlines()
    paths = set()
    counts = Counter()
    failures = 0
    for entry in manifest:
        digest, name = entry.split("  ", 1)
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or path in paths:
            raise ValueError(f"Invalid or duplicate entry {name!r}")
        paths.add(path)
        counts[name.split("/", 1)[0] if "/" in name else "metadata"] += 1
        try:
            if sha256(path.read_bytes()).hexdigest() != digest:
                print(f"CHANGED  {name}", file=sys.stderr)
                failures += 1
        except OSError as error:
            print(f"UNREADABLE  {name}  {error}", file=sys.stderr)
            failures += 1
    if counts != EXPECTED:
        print(f"Unexpected manifest counts {dict(counts)}", file=sys.stderr)
        return 1
    print(f"Verified {len(paths) - failures}/{len(paths)} files against data.sha256")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
