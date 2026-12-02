#!/usr/bin/env python3
"""Zero-trust 5-layer PDF validation gate, DOI slot addressing, and FileLock atomic CSV ledger writer."""
from __future__ import annotations

import csv
import fcntl
import hashlib
import os
import re
from pathlib import Path
from typing import Any

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz

MIN_PDF_BYTES = 20_480
MAX_PDF_BYTES = 160_000_000

BAD_PDF_TEXT_MARKERS = (
    "verify you are human",
    "just a moment...",
    "enable javascript and cookies",
    "cloudflare ray id",
    "are you a robot",
    "security challenge",
)


def norm_doi(value: str) -> str:
    """Normalize a DOI string to lowercase canonical form without URL prefix or trailing punctuation."""
    s = str(value or "").strip().lower()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s)
    s = re.sub(r"^doi:\s*", "", s, flags=re.I)
    return s.rstrip(" .;,)]}")


def doi_slot_path(store_root: Path, doi: str) -> Path:
    """Return content-addressed storage path: <store_root>/<sha256(norm_doi)[:20]>/paper.pdf."""
    digest = hashlib.sha256(norm_doi(doi).encode("utf-8")).hexdigest()[:20]
    return store_root / digest / "paper.pdf"


def title_token_overlap(expected: str, observed: str) -> float:
    """Compute token overlap ratio between expected title and observed text/metadata."""
    exp_tokens = set(re.findall(r"[a-z0-9\u4e00-\u9fff]{4,}", (expected or "").lower()))
    obs_text = (observed or "").lower()
    if len(exp_tokens) < 3:
        exp_tokens = set(re.findall(r"[a-z0-9\u4e00-\u9fff]{3,}", (expected or "").lower()))
        obs_tokens = set(re.findall(r"[a-z0-9\u4e00-\u9fff]{3,}", obs_text))
    else:
        obs_tokens = set(re.findall(r"[a-z0-9\u4e00-\u9fff]{4,}", obs_text))

    cov = (len(exp_tokens & obs_tokens) / len(exp_tokens)) if exp_tokens else 0.0
    cjk_exp = set(re.findall(r"[\u4e00-\u9fff]{2}", expected or ""))
    if len(cjk_exp) >= 4:
        cjk_obs = set(re.findall(r"[\u4e00-\u9fff]{2}", observed or ""))
        cov = max(cov, len(cjk_exp & cjk_obs) / len(cjk_exp))
    return cov


def validate_pdf(
    path: Path,
    doi: str,
    title: str = "",
    min_bytes: int = MIN_PDF_BYTES,
    max_bytes: int = MAX_PDF_BYTES,
) -> dict[str, Any]:
    """Run 5-layer zero-trust PDF validation (including 1963-2001 scanned metadata fallback)."""
    size = path.stat().st_size
    if size < min_bytes or size > max_bytes:
        raise ValueError(f"file_size_out_of_range:{size}_bytes")

    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("not_pdf_magic_header")

    with fitz.open(path) as doc:
        if doc.is_encrypted or len(doc) < 2:
            raise ValueError(f"encrypted_or_too_few_pages:encrypted={doc.is_encrypted},pages={len(doc)}")

        open_n = min(3, len(doc))
        head_text = "\n".join(doc[i].get_text() for i in range(open_n))
        head_lower = head_text.lower()
        for bad in BAD_PDF_TEXT_MARKERS:
            if bad in head_lower:
                raise ValueError(f"challenge_or_block_page_pdf:{bad}")

        compact_head = re.sub(r"\s+", "", head_lower)
        target_doi = norm_doi(doi)
        doi_ok = bool(target_doi and target_doi in compact_head)
        text_cov = title_token_overlap(title, head_text)

        if doi_ok or text_cov >= 0.55:
            return {
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "pages": len(doc),
                "doi_on_opening_pages": doi_ok,
                "title_word_coverage": round(text_cov, 4),
                "identity_method": "text_doi_or_title",
            }

        # Fallback exclusively for pure-image archival scans (e.g., 1963-2001 journals)
        open_images = sum(len(doc[i].get_images()) for i in range(open_n))
        if len(head_text.strip()) < 120 and open_images >= 2:
            meta_title = ((doc.metadata or {}).get("title") or "").strip()
            meta_cov = title_token_overlap(title, meta_title)
            if meta_title and meta_cov >= 0.55:
                return {
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                    "pages": len(doc),
                    "doi_on_opening_pages": False,
                    "title_word_coverage": round(meta_cov, 4),
                    "identity_method": "pdf_metadata_title_scanned",
                }
            raise ValueError(f"scanned_metadata_mismatch:cov={meta_cov:.3f}")

        raise ValueError(f"pdf_identity_unverified:doi_in_head={doi_ok},title_coverage={text_cov:.3f}")


class FileLock:
    """POSIX exclusive advisory file lock for concurrency-safe ledger writes (never nest locks)."""

    def __init__(self, lock_path: Path) -> None:
        self.lock_path = lock_path
        self._fh = None

    def __enter__(self) -> "FileLock":
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.lock_path, "a+", encoding="utf-8")
        fcntl.flock(self._fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc: object) -> bool:
        if self._fh is not None:
            try:
                fcntl.flock(self._fh, fcntl.LOCK_UN)
                self._fh.close()
            except Exception:
                pass
        return False


def atomic_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    """Atomically write CSV via dedicated FileLock + .tmp -> os.replace."""
    lock_path = path.with_suffix(path.suffix + ".lock")
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(lock_path):
        with tmp_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, path)
