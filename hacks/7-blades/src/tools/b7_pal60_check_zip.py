"""Check the published two-disc download against hack.json and the checkout."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


SRC = Path(__file__).resolve().parents[1]
GAME = SRC.parent


def check():
    metadata = json.loads((GAME / "hack.json").read_text(encoding="utf-8"))
    release, = (p for p in metadata["patches"] if p["format"] == "zip")
    archive = GAME / release["file"]
    if hashlib.sha256(archive.read_bytes()).hexdigest() != release["sha256"]:
        raise ValueError("Patcher ZIP differs from the published digest")
    if (SRC / "SHA256.txt").read_text().strip() != release["result_sha256"]:
        raise ValueError("The expected ISO digest differs from hack.json")

    required = {"patch.py", "audit.csv", "SHA256.txt", "tools/b7_pal60_disc.py",
                "tests/hardware/verify.py", "toolkit/rhtk/ps2.py"}
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        if len(set(names)) != len(names) or not required.issubset(names):
            raise ValueError("Duplicate or missing ZIP entries")
        for name in names:
            rel = PurePosixPath(name)
            if (rel.is_absolute() or ".." in rel.parts or ":" in name or "\\" in name
                    or rel.suffix not in {".py", ".md", ".txt", ".csv"}):
                raise ValueError(f"Unexpected ZIP entry {name!r}")
            # Normalize Git line endings and trailing blank lines in Python files.
            shipped = bundle.read(name).decode("utf-8").replace("\r\n", "\n")
            source = (SRC / rel).read_text(encoding="utf-8")
            if rel.suffix == ".py":
                shipped, source = shipped.rstrip("\n"), source.rstrip("\n")
            if shipped != source:
                raise ValueError(f"Download differs from source in {name}")
    print(f"Verified {archive.name}, ISO digest and {len(names)} source and test files")


if __name__ == "__main__":
    check()
