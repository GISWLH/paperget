# Case 3: Wiley TDM Serial Recovery + Rescuing 1963–2001 Pure-Scanned Archives

> **Pitfalls prevented**:
> 1. Small unsubscribed journals returning `403` triggering a false global circuit-breaker that skips high-yield subscribed journals later in the queue.
> 2. 1963–2001 scanned archival PDFs having `0` extractable text characters on pages 1–3 and failing standard DOI text matching.

---

## Step 1 — Configure `WILEY_TDM_CLIENT_TOKEN` Safely

Export your personal click-through TDM token in `~/.zshenv` (file mode `600`) and verify presence without echoing the secret:

```bash
zsh -c 'test -n "$WILEY_TDM_CLIENT_TOKEN" && printf "Wiley TDM token configured\n"'
```

---

## Step 2 — Serial Pacing & Error Classification Rules

- Run **1 strict serial worker** with **`>= 10.2s` delay** (including retries; do not spin up parallel workers or rotate IPs).
- **`429`**: Respect `Retry-After` / reset headers.
- **`403` / `404`**: Record per-article miss with sanitized HTTP status evidence — **NEVER trigger a global circuit-breaker on consecutive `403` responses**.
- **Consecutive `401`**: Halt the TDM route only on repeated `401` confirming token invalidation.

---

## Step 3 — Rescue 1963–2001 Pure-Image Scanned PDFs with `validate_pdf()`

Early Wiley archival scans contain raster page images with zero embedded text, yet carry accurate publisher metadata in `doc.metadata["title"]`. `scripts/pdf_gate_and_lock.py` enforces a strict guard so regular text PDFs cannot bypass text checks while pure scans are rescued cleanly:

```python
from pathlib import Path
from scripts.pdf_gate_and_lock import validate_pdf

metrics = validate_pdf(
    Path("scanned_archive_1984.pdf"),
    doi="10.1002/hyp.1984.old",
    title="Hydrological Processes in Mountain Catchments",
)
print(metrics["identity_method"])
# -> "pdf_metadata_title_scanned" (requires: non-encrypted, >=2 pages, <120 chars & >=2 images on pages 1-3, doc.metadata["title"] coverage >= 0.55)
```
