"""Fetch the small files the voice engine needs beside its models. Run once after cloning.

    uv run python -m scripts.fetch_assets

They are built into the installer, so the app never fetches them while running.
"""

from __future__ import annotations

import shutil

import nltk
import torch
from huggingface_hub import hf_hub_download

from app.models import load_models
from app.voice.engine import ASSETS

SMART_TURN = "smart-turn-v3.2-cpu.onnx"


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)

    model = load_models()["smart_turn"]
    shutil.copyfile(hf_hub_download(model.repo, SMART_TURN, revision=model.revision), ASSETS / SMART_TURN)

    # The engine loads Silero by this name, so it has to sit in torch's cache under this name.
    torch.hub.set_dir(str(ASSETS / "torch" / "hub"))
    torch.hub.load("snakers4/silero-vad", "silero_vad", trust_repo=True)

    for package in ("punkt_tab", "averaged_perceptron_tagger_eng"):
        if not nltk.download(package, download_dir=str(ASSETS / "nltk_data"), quiet=True):
            raise SystemExit(f"Couldn't download {package}. Check your internet connection.")

    # nltk leaves the archives beside what it unpacked.
    for archive in (ASSETS / "nltk_data").rglob("*.zip"):
        archive.unlink()

    print(f"Ready: {ASSETS}")


if __name__ == "__main__":
    main()
