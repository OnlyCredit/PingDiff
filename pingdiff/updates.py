"""Check the public stable release. Never run downloaded code automatically."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path
from . import REPO, __version__

API = f"https://api.github.com/repos/{REPO}/releases/latest"
LIMIT = 100 * 1024 * 1024


def release(data, current=__version__):
    if data.get("draft") or data.get("prerelease"):
        return
    tag = data.get("tag_name", "")
    match = re.fullmatch(r"(?:windows-|v)([0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5})", tag)
    if not match:
        return
    version = match[1]
    if tuple(map(int, version.split("."))) <= tuple(map(int, current.split("."))):
        return
    url = f"https://github.com/{REPO}/releases/download/{tag}/PingDiff.exe"
    for a in data.get("assets", []):
        if a.get("browser_download_url") == url and a.get("name") == "PingDiff.exe":
            digest = a.get("digest") or ""
            if re.fullmatch("sha256:[a-f0-9]{64}", digest) and 0 < a["size"] <= LIMIT:
                return version, url, digest[7:], a["size"]
    raise ValueError("Update is missing a verifiable Windows build.")


def fetch(url, limit):
    request = urllib.request.Request(
        url, headers={"User-Agent": "PingDiff/" + __version__}
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("Insecure redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Unexpected download size")
    return data


def check():
    return release(json.loads(fetch(API, 1024 * 1024)))


def download(info, destination):
    version, url, digest, size = info
    data = fetch(url, size)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Update verification failed. No file saved.")
    path = Path(destination)
    if path.suffix.lower() != ".exe":
        raise ValueError("Choose a new .exe filename.")
    with path.open("xb") as f:
        f.write(data)
    return path


def install(info, exe):
    """Keep the running image as a backup. Never execute the new download."""
    import uuid

    exe = Path(exe)
    if not exe.is_file() or exe.is_symlink() or exe.suffix.lower() != ".exe":
        raise ValueError("Open the installed EXE to update.")
    token = uuid.uuid4().hex
    stage = exe.with_name(f"{exe.stem}-{info[0]}-{token[:6]}.exe")
    backup = exe.with_name(f"{exe.name}.{token}.bak")
    download(info, stage)
    try:
        exe.rename(backup)
    except OSError:
        return stage
    try:
        stage.rename(exe)
    except OSError:
        backup.rename(exe)
        return stage
    return exe
