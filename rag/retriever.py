"""
Per-user FAISS retriever for VitalSense (offline-only).

Key design points
-----------------
* SentenceTransformer model: **all-MiniLM-L6-v2** (384-dim; CPU-friendly).
* One `IndexFlatIP` + `meta.json` per user under `data/faiss/{user_id}/`.
* All embeddings L2-normalised ⇒ inner-product == cosine similarity.
* Thread-safe writes via `filelock`.
* Light text chunking for long notes (200-400 tokens, 20 % overlap).

Usage
-----
```python
from rag.retriever import Retriever
r = Retriever()
r.add_entry(1, "Felt great after 5 km run", source="workout", ts="2025-08-30T12:00:00Z")
hits = r.retrieve(1, "running endurance", k=3)
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
import time
from datetime import datetime
from typing import Any, Dict, List, Sequence

import faiss  # type: ignore
import numpy as np
from filelock import FileLock
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def _ensure_dir(path: pathlib.Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _l2_normalise(vecs: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1e-12
    return vecs / norms


def _chunk_text(
    text: str,
    max_tokens: int = 300,
    overlap_ratio: float = 0.2,
) -> List[str]:
    words = text.split()
    if len(words) <= max_tokens:
        return [" ".join(words)]
    overlap = int(max_tokens * overlap_ratio)
    step = max_tokens - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunk = words[start : start + max_tokens]
        if not chunk:
            break
        chunks.append(" ".join(chunk))
        if start + max_tokens >= len(words):
            break
        return chunks


class Retriever:
    def __init__(
        self,
        base_dir: str = "data/faiss",
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    ) -> None:
        """
        Parameters
        ----------
        base_dir : str
            Root directory where per-user FAISS folders live.
        model_name : str
            Sentence-Transformers model to embed text.  Must be cached locally;
            no network calls are ever made.
        """
        self.base_dir = pathlib.Path(base_dir)
        _ensure_dir(self.base_dir)

        self.model_name = model_name
        self._model: SentenceTransformer | None = None  # lazy-loaded later

    # ---------------------------- Internal helpers ------------------------- #
    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            logger.info("Loading embedding model %s", self.model_name)
            self._model = SentenceTransformer(self.model_name, device="cpu")
        return self._model

    def _user_dir(self, user_id: int) -> pathlib.Path:
        d = self.base_dir / str(user_id)
        _ensure_dir(d)
        return d

    def _index_path(self, user_id: int) -> pathlib.Path:
        return self._user_dir(user_id) / "index.faiss"

    def _meta_path(self, user_id: int) -> pathlib.Path:
        return self._user_dir(user_id) / "meta.json"

    def _lock_path(self, user_id: int) -> pathlib.Path:
        return self._user_dir(user_id) / ".lock"

    def _load_index_meta(
        self, user_id: int
    ) -> tuple[faiss.IndexFlatIP, List[Dict[str, Any]]]:
        idx_path = self._index_path(user_id)
        meta_path = self._meta_path(user_id)

        if idx_path.exists():
            index = faiss.read_index(str(idx_path))
            with meta_path.open("r", encoding="utf-8") as fp:
                meta: List[Dict[str, Any]] = json.load(fp)
        else:
            # Create fresh index (384-dim by model spec)
            index = faiss.IndexFlatIP(384)
            meta = []
        return index, meta

    def _save_index_meta(
        self,
        user_id: int,
        index: faiss.IndexFlatIP,
        meta: List[Dict[str, Any]],
    ) -> None:
        faiss.write_index(index, str(self._index_path(user_id)))
        with self._meta_path(user_id).open("w", encoding="utf-8") as fp:
            json.dump(meta, fp, ensure_ascii=False, indent=2)

    def _embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        model = self._get_model()
        emb = model.encode(
            list(texts),
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=False,
        ).astype("float32")
        return _l2_normalise(emb)

    # ------------------------------ API ------------------------------------ #
    def add_entry(
        self, user_id: int, text: str, source: str, ts: str
    ) -> Dict[str, Any]:
        """
        Adds one (or many if chunked) document(s) to the user's index.
        Returns the last inserted metadata dict (useful mainly for single-chunk texts).
        """
        return self.add_bulk(
            user_id,
            items=[{"text": text, "source": source, "ts": ts}],
        )["last"]

    def add_bulk(self, user_id: int, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Bulk-insert multiple text items. Each item: {"text", "source", "ts"}.
        Returns {"count_added", "ntotal", "last"}.
        """
        lock = FileLock(str(self._lock_path(user_id)))
        with lock:
            index, meta = self._load_index_meta(user_id)

            texts_to_add: List[str] = []
            meta_to_add: List[Dict[str, Any]] = []

            for it in items:
                chunks = _chunk_text(it["text"])
                for chunk in chunks:
                    texts_to_add.append(chunk)
                    meta_to_add.append(
                        {
                            "user_id": user_id,
                            "text": chunk,
                            "source": it["source"],
                            "ts": it["ts"],
                            "added_at": _now_iso(),
                        }
                    )

            if not texts_to_add:
                return {"count_added": 0, "ntotal": index.ntotal, "last": None}

            emb = self._embed_batch(texts_to_add)
            index.add(emb)
            meta.extend(meta_to_add)

            self._save_index_meta(user_id, index, meta)

            logger.info(
                "User %s: added %d docs (total=%d)",
                user_id,
                len(meta_to_add),
                index.ntotal,
            )
            return {
                "count_added": len(meta_to_add),
                "ntotal": index.ntotal,
                "last": meta_to_add[-1],
            }

    def retrieve(self, user_id: int, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Returns top-k matches: [{"text", "score", "source", "ts"}]
        """
        index_path = self._index_path(user_id)
        if not index_path.exists():
            return []

        index, meta = self._load_index_meta(user_id)
        if index.ntotal == 0:
            return []

        emb = self._embed_batch([query])
        scores, idxs = index.search(emb, min(k, index.ntotal))
        hits: List[Dict[str, Any]] = []
        for score, idx in zip(scores[0].tolist(), idxs[0].tolist()):
            if idx == -1:
                continue
            m = meta[idx]
            hits.append(
                {
                    "text": m["text"],
                    "score": float(score),
                    "source": m["source"],
                    "ts": m["ts"],
                }
            )
        return hits

    def reindex_user(self, user_id: int, texts: List[Dict[str, Any]]) -> None:
        """
        Wipes and rebuilds the user's FAISS index from `texts`
        (list of {"text", "source", "ts"}).
        """
        lock = FileLock(str(self._lock_path(user_id)))
        with lock:
            index = faiss.IndexFlatIP(384)
            meta: List[Dict[str, Any]] = []

            all_chunks: List[str] = []
            for it in texts:
                for chunk in _chunk_text(it["text"]):
                    all_chunks.append(chunk)
                    meta.append(
                        {
                            "user_id": user_id,
                            "text": chunk,
                            "source": it["source"],
                            "ts": it["ts"],
                            "added_at": _now_iso(),
                        }
                    )
            if all_chunks:
                emb = self._embed_batch(all_chunks)
                index.add(emb)

            self._save_index_meta(user_id, index, meta)
            logger.info("User %s re-indexed (%d docs)", user_id, index.ntotal)

    def stats(self, user_id: int) -> Dict[str, Any]:
        idx_path = self._index_path(user_id)
        meta_path = self._meta_path(user_id)
        if not idx_path.exists():
            return {"count": 0, "dim": 0, "last_updated": None}
        index, meta = self._load_index_meta(user_id)
        last_updated = max(m.get("added_at", m["ts"]) for m in meta) if meta else None
        return {"count": index.ntotal, "dim": index.d, "last_updated": last_updated}
