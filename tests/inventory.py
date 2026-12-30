"""Count pinned upstream source files, including fixtures, without executing any code."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import tarfile

from upstream import ROOT, REV

CARGO_REV = "29ea6fb6a5db279426f4cc4e17aa385f05a0cfbc"
GROUPS = {
    "rust": (REV, ("tests/ui", "tests/ui-fulldeps", "tests/run-make", "tests/run-make-cargo",
                   "library/coretests/tests", "library/alloctests/tests", "library/std/tests")),
    "cargo": (CARGO_REV, ("tests/testsuite",)),
}


def inventory(archive, project, revision, paths):
    prefix = f"{project}-{revision}/"
    groups = {p: {} for p in paths}
    with tarfile.open(archive, "r|gz") as source:
        for entry in source:
            if not entry.isfile() or not entry.name.endswith(".rs"):
                continue
            if not entry.name.startswith(prefix):
                raise ValueError(f"Expected {project} sources for {revision}")
            name = entry.name[len(prefix):]
            for path, rows in groups.items():
                if not name.startswith(path + "/"):
                    continue
                if name in rows or len(rows) >= 30000 or entry.size > 16 * 1024 * 1024:
                    raise ValueError(f"Unexpected {project} archive entry")
                text = source.extractfile(entry).read()
                markers = len(re.findall(rb"(?m)^\s*#\[cargo_test(?:\(|\])", text)) if project == "cargo" else 0
                rows[name] = sha256(text).digest(), markers
    for path, rows in groups.items():
        digest = sha256()
        if not rows:
            raise ValueError(f"Missing {path}")
        for name in sorted(rows):
            digest.update(name.encode() + b"\0" + rows[name][0])
        yield (project, revision, path, str(len(rows)),
               str(sum(r[1] for r in rows.values())) if project == "cargo" else "", digest.hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT / ".toolchain/upstream07")
    parser.add_argument("--write", action="store_true", help="update the inventory for review")
    args = parser.parse_args()
    output = Path(__file__).with_name("inventory.csv")
    lines = ["project,revision,path,rs_files,cargo_test_markers,path_content_sha256"]
    for project, (revision, paths) in GROUPS.items():
        archive = args.directory / (project + ".tar.gz")
        for row in inventory(archive, project, revision, paths):
            lines.append(",".join(row))
    text = "\n".join(lines) + "\n"
    if args.write:
        output.write_text(text, encoding="utf-8")
    elif text != output.read_text(encoding="utf-8"):
        raise SystemExit("Upstream inventory differs from the pinned file")
    print(text, end="")


if __name__ == "__main__":
    main()
