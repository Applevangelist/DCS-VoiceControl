"""Copies all license texts into the Windows package. Used by the GitHub workflow after PyInstaller.

    python licenses/collect.py dist/VoiceControl

Stops the build if the package contains a library that THIRD-PARTY.md does not cover.
"""
import re
import shutil
import sys
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
# THIRD-PARTY.md is written for these versions. After an update, check the libraries, texts and links there.
VERSIONS = {"av": "17.1.0", "ctranslate2": "4.9.5"}
# Libraries of these packages without version and hash.
LIBRARIES = {
    "ctranslate2": {"ctranslate2", "libiomp5md"},
}
# FFmpeg and its codecs (GPL) must not be in the package.
FORBIDDEN = re.compile(r"^(av|avcodec|avformat|avutil|avfilter|avdevice|swresample|swscale|libx26[45])([-.].*)?$", re.I)
IS_LICENSE = re.compile(r"(licen[cs]e|copying|notice|authors)", re.I)
# These packages have no text of their own, see THIRD-PARTY.md.
COVERED = {"ctranslate2", "tokenizers"}
# Only needed for the build. Of av, only the Opus library is in the package.
BUILD_ONLY = {"av"}


def check(package):
    problems = [f"{name} is {metadata.version(name)}, not {version}"
                for name, version in VERSIONS.items() if metadata.version(name) != version]
    for folder, known in LIBRARIES.items():
        found = {re.sub(r"(-\d+)*(-[0-9a-f]{32})?$", "", path.stem) for path in (package / "_internal" / folder).glob("*.dll")}
        if not found:
            problems.append(f"no libraries in {folder}")
        problems += [f"unknown library {name} in {folder}" for name in sorted(found - known)]
    if not (package / "_internal" / "opus.dll").is_file():
        problems.append("opus.dll is missing")
    problems += [f"{path.name} must not be in the package" for path in (package / "_internal").rglob("*") if FORBIDDEN.match(path.name)]
    if problems:
        raise SystemExit("Update licenses/THIRD-PARTY.md and collect.py: " + ", ".join(problems))


def collect(package):
    target = package / "licenses"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(HERE, target, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    target = target / "python-packages"
    target.mkdir()
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", target / "Python.txt")
    missing = []
    for dist in metadata.distributions():
        name, count = dist.metadata["Name"], 0
        if name.lower() in BUILD_ONLY:
            continue
        for file in dist.files or []:
            path = Path(dist.locate_file(file))
            # Texts are in the metadata or directly in the folder of the package. Not the ones of code inside other packages.
            inside = ".dist-info" in file.parts[0] or len(file.parts) == 2
            if inside and IS_LICENSE.search(file.name) and path.suffix not in (".py", ".pyc", ".pyi") and path.is_file():
                shutil.copy(path, target / f"{name}-{'-'.join(file.parts[1:]).replace('licenses-', '')}")
                count += 1
        if not count and name.lower() not in COVERED:
            missing.append(f"{name} ({dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'unknown'})")
    print(f"{len(list(target.iterdir()))} license texts of Python packages")
    if missing:
        print("Without a text in the package:", ", ".join(missing))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
    collect(Path(sys.argv[1]))
