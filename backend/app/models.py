"""Models by role: read models.yaml, find or download the pinned files."""

from __future__ import annotations

import io
import logging
import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MODELS_FILE = Path(os.environ.get("AKHORA_MODELS_FILE", ROOT / "models.yaml"))
DATA = Path(os.environ.get("AKHORA_DATA", ROOT / "backend" / ".data"))
VOICE_ROLES = ("stt", "tts", "fast")

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Model:
    role: str
    repo: str
    revision: str
    licence: str
    size_gb: float
    label: str = ""
    min_memory_gb: int = 0  # set only for the language models people can choose between


def load_models(path: Path = MODELS_FILE) -> dict[str, Model]:
    raw = yaml.safe_load(path.read_text()) or {}
    models = {role: Model(role=role, **fields) for role, fields in raw.items()}
    for model in models.values():
        if not re.fullmatch(r"[0-9a-f]{40}", str(model.revision)):
            raise ValueError(f"{model.role}: revision must be a full commit hash")
    return models


def named_link(model: Model, snapshot: Path, folder: Path) -> Path:
    """mlx-audio guesses the model type from the folder name, but snapshots are named by hash."""
    link = folder / model.repo.split("/")[-1]
    folder.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() and link.readlink() != snapshot:
        link.unlink()
    if not link.is_symlink():
        link.symlink_to(snapshot, target_is_directory=True)
    return link


def installed(model: Model) -> Path | None:
    """Find a complete pinned copy in the app's folder or the shared Hugging Face cache. Never uses the network."""
    from huggingface_hub import snapshot_download

    for cache in (DATA / "models", None):
        try:
            snapshot = snapshot_download(model.repo, revision=model.revision, cache_dir=cache, local_files_only=True)
        except Exception:  # noqa: BLE001 - any failure means this cache has no usable copy
            continue
        if _complete(Path(snapshot)):
            return named_link(model, Path(snapshot), DATA / "links")
    return None


def _complete(snapshot: Path) -> bool:
    # A stopped download leaves the small files in place without the weights.
    return any(file.exists() for file in snapshot.glob("*.safetensors"))


class Downloader:
    """Finds models, and downloads missing ones in the background. Safe to restart: files resume."""

    def __init__(self, models: list[Model]) -> None:
        self.models = models  # the ones being downloaded, or needed next
        self.error: str | None = None
        self._thread: threading.Thread | None = None
        self._ready: dict[str, Path] = {}
        self._missing: set[str] = set()
        self._received: tuple[str, list] = ("", [])  # role being downloaded, and its byte counters

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def find(self, model: Model) -> Path | None:
        """The model's folder, or None while it is missing."""
        if model.role in self._ready or (model.role in self._missing and not self.running):
            return self._ready.get(model.role)
        if path := installed(model):
            self._ready[model.role] = path
        elif not self.running:
            self._missing.add(model.role)
        return path

    def progress(self) -> dict[str, float]:
        total = sum(model.size_gb for model in self.models)
        done = sum(self._size_gb(model) for model in self.models)
        return {"done_gb": round(min(done, total), 2), "total_gb": round(total, 2)}

    def _size_gb(self, model: Model) -> float:
        if model.role in self._ready:
            return model.size_gb
        blobs = DATA / "models" / f"models--{model.repo.replace('/', '--')}" / "blobs"
        size = 0
        for file in blobs.glob("*"):
            try:
                size += file.stat().st_size
            except FileNotFoundError:  # renamed when it finished
                pass
        # Large files reach the disk late, so also ask how much has arrived.
        role, counters = self._received
        if role == model.role:
            size = max([size, *(counter.n for counter in counters)])
        return min(size / 1e9, model.size_gb)

    def start(self, models: list[Model]) -> None:
        if not self.running:
            self.models = models
            self.error = None
            self._missing.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def _run(self) -> None:
        for model in self.models:
            if model.role in self._ready:
                continue
            for attempt in range(5):
                counters: list = []
                self._received = (model.role, counters)
                try:
                    download(model, DATA / "models", counters)
                    break
                except Exception as error:  # noqa: BLE001 - network failures come in many types
                    logger.warning("Download of %s failed (attempt %d): %s", model.repo, attempt + 1, error)
                    time.sleep(2**attempt)
            else:
                self.error = "The download stopped. Check your internet connection and free disk space, then try again."
                return


def download(model: Model, cache: Path | None = None, counters: list | None = None) -> None:
    """Fetch the pinned files. With counters, add the library's running byte counts to it and print nothing."""
    from huggingface_hub import snapshot_download
    from tqdm import tqdm

    class Counter(tqdm):
        def __init__(self, *args, **options) -> None:
            super().__init__(*args, **{**options, "file": io.StringIO()})
            if options.get("unit") == "B":
                counters.append(self)

    snapshot_download(
        model.repo, revision=model.revision, cache_dir=cache, tqdm_class=None if counters is None else Counter
    )


if __name__ == "__main__":
    wanted = sys.argv[1:]
    for role, entry in load_models().items():
        if not wanted or role in wanted:
            print(f"{role}: {entry.repo} ({entry.size_gb} GB)", flush=True)
            download(entry)
            print("  ready:", installed(entry), flush=True)
