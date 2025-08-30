#!/usr/bin/env python
"""
Prepare local directories and (optionally) pre-cache models for offline use.

Run:
    python scripts/prep_offline.py --cache

It will:
* Ensure data/faiss and .hf_cache exist
* Optionally attempt to download and cache:
    - sentence-transformers/all-MiniLM-L6-v2
    - mistralai/Mistral-7B-Instruct-v0.3
  (silently skip if offline)
* Print env var instructions for fully offline execution.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


HF_MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "mistralai/Mistral-7B-Instruct-v0.3",
]


def mkdirs():
    Path("data/faiss").mkdir(parents=True, exist_ok=True)
    Path(".hf_cache").mkdir(parents=True, exist_ok=True)


def pre_cache_models():
    try:
        from transformers import AutoTokenizer, AutoModel
        from sentence_transformers import SentenceTransformer
    except Exception as e:
        print("⚠️  transformers or sentence-transformers not installed; skipping cache.")
        return

    os.environ["HF_HOME"] = str(Path(".hf_cache").resolve())
    for model_name in HF_MODELS:
        try:
            print(f"📥  Caching {model_name} ...")
            if "sentence-transformers" in model_name:
                SentenceTransformer(model_name, device="cpu")
            else:
                AutoTokenizer.from_pretrained(model_name)
                AutoModel.from_pretrained(model_name)
        except Exception as err:
            print(f"⚠️  Could not cache {model_name}: {err}")


def main():
    parser = argparse.ArgumentParser(description="Prepare VitalSense offline cache.")
    parser.add_argument(
        "--cache",
        action="store_true",
        help="Attempt to download & cache models if internet is available.",
    )
    args = parser.parse_args()

    mkdirs()
    if args.cache:
        pre_cache_models()

    print(
        "\n✅  Prep done. For offline runs, add the following to your shell profile:\n"
        'export HF_HOME="$(pwd)/.hf_cache"\n'
        "export TRANSFORMERS_OFFLINE=1\n"
        "# If using llama.cpp backend:\n"
        'export VITALSENSE_GGUF_MODEL="./models/mistral-7b-instruct-q4_k_m.gguf"\n'
    )


if __name__ == "__main__":
    sys.exit(main())
