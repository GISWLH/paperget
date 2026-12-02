# Case 1: Large-Scale 3-Stage DOI Funnel Under an Active Clash TUN Proxy

> **Goal**: Turn a 10,000-row DOI master table (`Result/doi_list.csv`) into SHA-256 verified PDFs at `data/raw/papers/<sha256[:20]>/paper.pdf` without disabling your host proxy.

---

## Step 1 — Pre-flight Network Isolation Check

When Clash TUN (`utun`, Fake-IP `198.18.0.0/15`) is running on macOS, verify that direct physical-NIC DNS bypasses Fake-IP before launching downloads:

```bash
python3 scripts/direct_nic_forwarder.py --bind-iface en0 --check-network
```

Expected output confirms real non-Fake-IP DNS resolution (no `198.18.*` addresses):

```text
[CHECK] iface=en0 dns=['10.x.x.x'] api.openalex.org=['104.x.x.x']
```

---

## Step 2 — Execute the Three-Stage Funnel

1. **Stage 0 (Local & Sibling Store Reuse)**:
   Compute `sha256(norm_doi(doi))[:20]` for each row in `sample_doi_list.csv` and check local + sibling `data/raw/papers/` slots using `scripts/pdf_gate_and_lock.py`:
   ```python
   from pathlib import Path
   from scripts.pdf_gate_and_lock import doi_slot_path, validate_pdf

   slot = doi_slot_path(Path("data/raw/papers"), "10.5194/bg-21-2145-2024")
   if slot.is_file():
       metrics = validate_pdf(slot, doi="10.5194/bg-21-2145-2024", title="...")
   ```
2. **Stage 1A (OpenAlex + Unpaywall Pre-Triage)**:
   Batch-query OpenAlex (`45 DOIs/req`), then fall back to Unpaywall — **explicitly keeping Unpaywall enabled for `10.3390/` (MDPI) and `10.1016/` (Elsevier)** to catch PMC / EuropePMC / institutional repository OA mirrors before hitting publisher domains.
3. **Stage 1B (Public OA + Optional Grey Sweep)**:
   Download PMC / Copernicus / Frontiers / PLOS mirrors first; for MDPI, always rank third-party OA mirrors ahead of `mdpi.com` (official domain runs single-mutex `>= 10s`, 3-strike `1800s` cooldown). Unless `legal_only` / `scihub_enabled=false` is set, sweep remaining misses through rate-limited Sci-Hub / LibGen lanes before queuing residual publisher DOIs.
4. **Stage 2 (Institutional Tail Recovery)**:
   Split residual DOIs cleanly by prefix:
   - `10.1007/` (Springer Nature) → direct physical-NIC HTTP `/content/pdf/` (`4` workers, `>= 0.6s`)
   - `10.1002/`, `10.1029/`, `10.1111/` (Wiley) → [Case 3: Wiley TDM](../../examples/case3_wiley_tdm/README.md)
   - `10.1016/` (Elsevier) → [Case 2: Elsevier CDP](../../examples/case2_elsevier_cdp/README.md)

---

## Step 3 — Zero-Trust Validation & Atomic Commit

Verify and promote every downloaded file via `validate_pdf()` + `atomic_write_csv()`, ensuring each shared ledger (`doi_list.csv`, `downloaded_pdf_manifest.csv`, `funnel_audit.csv`) acquires its own non-nested `FileLock`.
