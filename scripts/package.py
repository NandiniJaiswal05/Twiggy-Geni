"""Build a reproducible source snapshot from known inputs, without workstation state."""

import hashlib
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from twiggy import __version__

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = (
    ".dockerignore",
    ".gcloudignore",
    ".env.example",
    ".gitattributes",
    ".gitignore",
    ".github/workflows/quality.yml",
    "app.py",
    "Dockerfile",
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "requirements.txt",
    "requirements-dev.txt",
    "pyproject.toml",
    "twiggy/**/*.py",
    "tests/**/*.py",
    "scripts/*.py",
    "evaluations/*.py",
    "documentation/**/*.md",
    "documentation/images/home.png",
    "documentation/images/pune-rain.png",
    "documentation/images/split-review.png",
    "metrics/README.md",
    "metrics/local-*.json",
    "metrics/cloud-*.json",
    "model/encoder.onnx",
    "model/tokenizer.json",
    "model/meal_styles.json",
    "model/examples.json",
    "model/LICENSE",
    "model/README.md",
    "static/*.js",
    "static/*.css",
    "static/*.svg",
    "static/*.webp",
    "static/index.html",
    "static/OFL.txt",
    "static/dm.ttf",
    "data/SHA256SUMS",
    "deploy/cloud-run/cloudbuild.yaml",
    "deploy/cloud-run/service.yaml.template",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    paths = set()
    for pattern in INCLUDE:
        found = list(ROOT.glob(pattern))
        if not found:
            raise ValueError(f"Missing required input: {pattern}")
        paths.update(found)
    checks = (ROOT / "data/SHA256SUMS").read_text("utf8").splitlines()
    if len(checks) != 6:
        raise ValueError("Incomplete catalogue manifest")
    for line in checks:
        digest, name = line.split()
        file = ROOT / "data" / name
        if (
            file.resolve().parent != ROOT / "data/twiggy_genie_v1"
            or sha256(file) != digest
        ):
            raise ValueError(f"Unexpected catalogue file: {name}")
        paths.add(file)
    for path in paths:
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Unsafe source file: {path.name}")
        if path.suffix == ".md":
            for link in re.findall(
                r"\]\((?!https?://)([^)]+)\)", path.read_text("utf8")
            ):
                target = link.split("#", 1)[0]
                if target and (path.parent / target).resolve() not in paths:
                    raise ValueError(f"Broken packaged link: {path.name} → {link}")
    return sorted(paths, key=lambda p: p.as_posix())


def main():
    paths = inputs()
    dest = ROOT / "dist" / f"Twiggy-Genie-v{__version__}.zip"
    dest.parent.mkdir(exist_ok=True)
    temp = dest.with_suffix(".tmp")
    with ZipFile(temp, "w") as archive:
        for path in paths:
            entry = ZipInfo(path.relative_to(ROOT).as_posix())
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(temp) as archive:
        if archive.testzip() is not None:
            raise ValueError("Corrupt ZIP")
    temp.replace(dest)
    checksum = sha256(dest)
    dest.with_suffix(".zip.sha256").write_text(
        f"{checksum}  {dest.name}\n", encoding="ascii"
    )
    print(f"{dest.relative_to(ROOT)}: {len(paths)} files, SHA256 {checksum}")


if __name__ == "__main__":
    main()
