"""Unit tests for paperget core scripts: validation gates, Fake-IP blocking, and FileLock atomic CSV."""
from __future__ import annotations

import csv
from pathlib import Path
import sys

import pymupdf as fitz
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import direct_nic_forwarder as dnf  # noqa: E402
import pdf_gate_and_lock as pgl  # noqa: E402


def _make_pdf(
    path: Path,
    pages_text: list[str],
    meta_title: str = "",
    embed_images: bool = False,
    pad_to_bytes: int = 24_000,
) -> Path:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
        if embed_images:
            # Tiny valid 8x8 PNG embedded to simulate raster scan pages
            from PIL import Image
            import io

            buf = io.BytesIO()
            Image.new("RGB", (8, 8), (220, 220, 220)).save(buf, format="PNG")
            page.insert_image(fitz.Rect(72, 120, 200, 240), stream=buf.getvalue())
    if meta_title:
        doc.set_metadata({"title": meta_title})
    raw = doc.tobytes()
    doc.close()
    if len(raw) < pad_to_bytes:
        raw += b"\n%" + (b"0" * (pad_to_bytes - len(raw) - 2))
    path.write_bytes(raw)
    return path


def test_norm_doi_and_slot() -> None:
    assert pgl.norm_doi(" HTTPS://dx.doi.org/10.1029/2024EF005714. ") == "10.1029/2024ef005714"
    assert pgl.norm_doi("doi: 10.5194/bg-21-2145-2024;") == "10.5194/bg-21-2145-2024"
    slot = pgl.doi_slot_path(Path("/tmp/store"), "10.1029/2024EF005714")
    assert slot.name == "paper.pdf"
    assert len(slot.parent.name) == 20


def test_validate_pdf_standard_text_passes(tmp_path: Path) -> None:
    pdf = _make_pdf(
        tmp_path / "good.pdf",
        ["DOI: 10.5194/bg-21-2145-2024\nSalt marsh carbon dioxide fluxes", "Page 2 observations"],
    )
    res = pgl.validate_pdf(pdf, doi="10.5194/bg-21-2145-2024", title="Salt marsh fluxes")
    assert res["pages"] == 2
    assert res["doi_on_opening_pages"] is True
    assert res["identity_method"] == "text_doi_or_title"


def test_validate_pdf_rejects_challenge_text(tmp_path: Path) -> None:
    pdf = _make_pdf(
        tmp_path / "challenge.pdf",
        ["Just a moment... Verify you are human before continuing", "Cloudflare Ray ID: abc123"],
    )
    with pytest.raises(ValueError, match="challenge_or_block_page_pdf"):
        pgl.validate_pdf(pdf, doi="10.1016/j.jhydrol.2023.130112", title="Pan evaporation")


def test_validate_pdf_rejects_stale_capture_bleed(tmp_path: Path) -> None:
    pdf = _make_pdf(
        tmp_path / "wrong.pdf",
        ["Completely unrelated quantum chromodynamics manuscript", "Page 2 quarks"],
    )
    with pytest.raises(ValueError, match="pdf_identity_unverified"):
        pgl.validate_pdf(
            pdf,
            doi="10.1016/j.jhydrol.2023.130112",
            title="Long term pan evaporation trends across basins",
        )


def test_validate_pdf_rescues_pure_scanned_archive_metadata(tmp_path: Path) -> None:
    pdf = _make_pdf(
        tmp_path / "scanned_1978.pdf",
        ["", ""],
        meta_title="Hydrological Processes in Mountain Catchments",
        embed_images=True,
    )
    res = pgl.validate_pdf(
        pdf,
        doi="10.1002/hyp.1978.001",
        title="Hydrological Processes in Mountain Catchments",
    )
    assert res["identity_method"] == "pdf_metadata_title_scanned"
    assert res["title_word_coverage"] >= 0.55


def test_atomic_write_csv_with_filelock(tmp_path: Path) -> None:
    csv_path = tmp_path / "Result" / "doi_list.csv"
    rows = [
        {"doi": "10.5194/bg-21-2145-2024", "pdf_status": "downloaded"},
        {"doi": "10.1029/2024ef005714", "pdf_status": "pending"},
    ]
    pgl.atomic_write_csv(csv_path, ["doi", "pdf_status"], rows)
    assert csv_path.exists()
    assert not csv_path.with_suffix(".csv.tmp").exists()
    with csv_path.open("r", encoding="utf-8") as fh:
        loaded = list(csv.DictReader(fh))
    assert loaded == rows


def test_forwarder_blocks_fake_ip_and_loopback() -> None:
    assert dnf.is_forbidden_host("198.18.0.42") is True
    assert dnf.is_forbidden_host("198.19.255.1") is True
    assert dnf.is_forbidden_host("127.0.0.1") is True
    assert dnf.is_forbidden_host("localhost") is True
    assert dnf.is_forbidden_host("api.openalex.org") is False

    with pytest.raises(ValueError, match="forbidden_target_ip"):
        dnf.validate_resolved_ips(["198.18.12.34"])
    dnf.validate_resolved_ips(["93.184.216.34"])
