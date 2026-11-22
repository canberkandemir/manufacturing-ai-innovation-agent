"""Checksum-aware acquisition of the public Zenodo source datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import ssl
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Callable
from urllib.request import urlopen

import certifi

from .config import DATASETS


ZENODO_RECORD_ID = "17855209"
ZENODO_API_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
REQUIRED_FILENAMES = tuple(spec.filename for spec in DATASETS)
UrlOpener = Callable[[str], BinaryIO]


class DatasetDownloadError(RuntimeError):
    """Raised when remote metadata or a local/downloaded file is invalid."""


@dataclass(frozen=True)
class RemoteFile:
    filename: str
    size: int
    checksum_algorithm: str
    checksum_digest: str
    url: str


def secure_urlopen(url: str) -> BinaryIO:
    """Open HTTPS URLs with a maintained CA bundle and certificate checks enabled."""
    context = ssl.create_default_context(cafile=certifi.where())
    return urlopen(url, context=context)


def _digest(path: Path, algorithm: str) -> str:
    try:
        hasher = hashlib.new(algorithm, usedforsecurity=False)
    except TypeError:  # pragma: no cover - compatibility with older Python builds
        hasher = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _read_json(url: str, opener: UrlOpener) -> dict[str, object]:
    with opener(url) as response:
        return json.load(response)


def fetch_manifest(
    api_url: str = ZENODO_API_URL, opener: UrlOpener = secure_urlopen
) -> dict[str, RemoteFile]:
    metadata = _read_json(api_url, opener)
    if str(metadata.get("id")) != ZENODO_RECORD_ID:
        raise DatasetDownloadError(
            f"Unexpected Zenodo record id {metadata.get('id')!r}; expected {ZENODO_RECORD_ID}"
        )
    manifest: dict[str, RemoteFile] = {}
    for item in metadata.get("files", []):
        filename = item.get("key")
        if filename not in REQUIRED_FILENAMES:
            continue
        checksum = str(item.get("checksum", ""))
        if ":" not in checksum:
            raise DatasetDownloadError(f"Missing checksum for {filename}")
        algorithm, digest = checksum.split(":", 1)
        url = item.get("links", {}).get("self")
        if not url:
            raise DatasetDownloadError(f"Missing content URL for {filename}")
        manifest[filename] = RemoteFile(
            filename=filename,
            size=int(item["size"]),
            checksum_algorithm=algorithm.lower(),
            checksum_digest=digest.lower(),
            url=str(url),
        )
    missing = sorted(set(REQUIRED_FILENAMES) - set(manifest))
    if missing:
        raise DatasetDownloadError(f"Zenodo metadata is missing required files: {missing}")
    return manifest


def verify_file(path: Path, remote: RemoteFile) -> tuple[bool, str]:
    if not path.is_file():
        return False, "missing"
    actual_size = path.stat().st_size
    if actual_size != remote.size:
        return False, f"size mismatch: expected {remote.size}, got {actual_size}"
    actual_digest = _digest(path, remote.checksum_algorithm)
    if actual_digest.lower() != remote.checksum_digest:
        return False, (
            f"{remote.checksum_algorithm} mismatch: expected {remote.checksum_digest}, "
            f"got {actual_digest}"
        )
    return True, "valid"


def _download_one(destination: Path, remote: RemoteFile, opener: UrlOpener) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".download", dir=destination.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output, opener(remote.url) as response:
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                output.write(chunk)
        valid, reason = verify_file(temporary, remote)
        if not valid:
            raise DatasetDownloadError(
                f"Downloaded {remote.filename} failed verification: {reason}"
            )
        # The caller already proved destination does not exist. This atomic move
        # prevents partially downloaded datasets from becoming visible.
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def download_datasets(
    raw_dir: Path,
    api_url: str = ZENODO_API_URL,
    opener: UrlOpener = secure_urlopen,
) -> dict[str, str]:
    manifest = fetch_manifest(api_url, opener)
    outcomes: dict[str, str] = {}
    for filename in REQUIRED_FILENAMES:
        destination = raw_dir / filename
        remote = manifest[filename]
        if destination.exists():
            valid, reason = verify_file(destination, remote)
            if valid:
                outcomes[filename] = "already valid"
                continue
            raise DatasetDownloadError(
                f"Refusing to overwrite existing {destination}: {reason}. "
                "Move or remove it explicitly, then run the downloader again."
            )
        _download_one(destination, remote, opener)
        outcomes[filename] = "downloaded and verified"
    return outcomes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download and verify the four Stage 1 datasets from Zenodo"
    )
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    print(json.dumps(download_datasets(args.raw_dir), indent=2))


if __name__ == "__main__":
    main()
