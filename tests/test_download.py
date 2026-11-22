from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest

from manufacturing_ai.config import DATASETS
from manufacturing_ai.download import DatasetDownloadError, download_datasets


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def _fake_remote() -> tuple[str, dict[str, bytes], callable]:
    api_url = "https://example.test/api/records/17855209"
    payloads = {
        spec.filename: f"synthetic fixture for {spec.filename}\n".encode()
        for spec in DATASETS
    }
    files = []
    for filename, content in payloads.items():
        files.append(
            {
                "key": filename,
                "size": len(content),
                "checksum": f"md5:{hashlib.md5(content).hexdigest()}",
                "links": {"self": f"https://example.test/files/{filename}"},
            }
        )
    metadata = json.dumps({"id": 17855209, "files": files}).encode()

    def opener(url: str) -> FakeResponse:
        if url == api_url:
            return FakeResponse(metadata)
        filename = url.rsplit("/", 1)[-1]
        return FakeResponse(payloads[filename])

    return api_url, payloads, opener


def test_downloads_verifies_and_skips_valid_files(tmp_path: Path) -> None:
    api_url, payloads, opener = _fake_remote()
    raw_dir = tmp_path / "raw"
    first = download_datasets(raw_dir, api_url, opener)
    assert set(first.values()) == {"downloaded and verified"}
    assert {path.name: path.read_bytes() for path in raw_dir.iterdir()} == payloads

    second = download_datasets(raw_dir, api_url, opener)
    assert set(second.values()) == {"already valid"}


def test_refuses_to_overwrite_invalid_existing_file(tmp_path: Path) -> None:
    api_url, _, opener = _fake_remote()
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / DATASETS[0].filename).write_bytes(b"user data")
    with pytest.raises(DatasetDownloadError, match="Refusing to overwrite"):
        download_datasets(raw_dir, api_url, opener)
