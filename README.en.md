<div align="center">

<img src="assets/brand/banner.svg" alt="paperget — DOIs in. Verified PDFs out." width="100%">

### From 10,000-row DOI master tables to SHA-256 verified PDFs: physical-NIC proxy bypass, publisher pacing, and zero-trust atomic ledgers.

[![CI](https://github.com/GISWLH/paperget/actions/workflows/ci.yml/badge.svg)](https://github.com/GISWLH/paperget/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-142723)
![License](https://img.shields.io/badge/license-MIT-84cc16)
[![Agent Skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex-0284c7)](SKILL.md)
[![Suite](https://img.shields.io/badge/suite-paperget%20%C2%B7%20litmine%20%C2%B7%20plotback-10b981)](#the-litmine-3-repo-stack)

[简体中文](README.md) · **English**

[Quick Start](#quick-start) · [3-Stage Funnel](#three-stage-batch-funnel) · [Module Guide](#module-by-module-usage) · [Case Studies](#case-studies--tutorials) · [Agent Setup](#use-as-an-ai-agent-skill) · [Compliance](#compliance--safety)

<table>
  <tr>
    <td align="center" width="200"><img src="assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>paperget</b><br><sub>Fetch and verify PDFs</sub></td>
    <td align="center" width="200"><a href="https://github.com/GISWLH/litmine"><img src="https://raw.githubusercontent.com/GISWLH/litmine/main/assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>litmine</b></a><br><sub>Extract data from papers</sub></td>
    <td align="center" width="200"><a href="https://github.com/GISWLH/plotback"><img src="https://raw.githubusercontent.com/GISWLH/plotback/main/assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>plotback</b></a><br><sub>Digitize curves</sub></td>
  </tr>
</table>

</div>

---

Running a 10,000-paper literature harvest quickly teaches you that `requests.get()` is the easy 1%. The real failures are subtle: host VPN/TUN proxies (`198.18.0.0/15` Fake-IP) silently stripping institutional IP recognition, ScienceDirect returning `403` even on Gold OA or deadlocking a CDP session when a 35 MB PDF times out, unsubscribed niche journals causing false global `403` circuit-breakers in Wiley TDM, 1963–2001 scanned archives being rejected for having zero text characters, and concurrent recovery workers corrupting `doi_list.csv`.

**paperget** distills battle-tested large-scale engineering rules into a ready-to-install **AI Agent Skill ([`SKILL.md`](SKILL.md))** plus standalone, tested Python utilities.

<table>
<tr>
<td width="33%" valign="top">

**🔀 3-Stage Acquisition Funnel**<br>
Zero-cost local/sibling `sha256[:20]` reuse → OpenAlex + Unpaywall pre-triage & OA sweep → targeted institutional recovery.

</td>
<td width="33%" valign="top">

**🌐 Physical-NIC Proxy Bypass**<br>
Keep host Clash TUN running untouched: bind Python sockets via `IP_BOUND_IF` (`en0`) and route debugging Chrome through a zero-MITM `127.0.0.1` forwarder.

</td>
<td width="33%" valign="top">

**🛡️ Publisher Anti-Pitfall Matrix**<br>
Elsevier first-human gate + `>=240s` CDP hidden tabs; Wiley `>=10.2s` serial without `403` global breakers; MDPI 3rd-party priority + `1800s` cooldown.

</td>
</tr>
<tr>
<td valign="top">

**🔍 5-Layer Zero-Trust PDF Gate**<br>
Verifies `%PDF-`, `20KB–160MB`, unencrypted `>=2` pages, challenge-page rejection, DOI/title overlap, plus 1963–2001 scanned `doc.metadata["title"]` rescue.

</td>
<td valign="top">

**🔒 FileLock Atomic Ledgers**<br>
Non-nested per-file `FileLock` + `.tmp -> os.replace` ensures concurrent Wiley & Elsevier background pipelines never clobber CSV state.

</td>
<td valign="top">

**🔌 17-Tool MCP Compatible**<br>
Routes ad-hoc lookups, citation expansion, WebVPN setup, and Zotero export to compatible `scansci-pdf` MCP tools while respecting `legal_only`.

</td>
</tr>
</table>

---

## Quick Start

```bash
git clone https://github.com/GISWLH/paperget.git && cd paperget
python3 -m venv .venv && source .venv/bin/activate
python -m pip install pytest pymupdf pillow matplotlib

# 1. Run core unit tests (Fake-IP blocking, 5-layer PDF gate, 1963-2001 scan fallback, atomic FileLock CSV)
python -m pytest -v

# 2. Verify direct physical-NIC DNS resolution bypassing Clash Fake-IP
python scripts/direct_nic_forwarder.py --bind-iface en0 --check-network
```

Install as an **AI Agent Skill**:

```bash
git clone https://github.com/GISWLH/paperget.git ~/.claude/skills/paperget   # Claude Code
git clone https://github.com/GISWLH/paperget.git ~/.codex/skills/paperget    # Codex
git clone https://github.com/GISWLH/paperget.git ~/.agents/skills/paperget   # Universal Agents
```

---

## Three-Stage Batch Funnel

```mermaid
flowchart LR
    A["DOI Master Table<br/>Result/doi_list.csv"] --> S0["Stage 0 · Local & Sibling Reuse<br/>sha256(norm_doi)[:20]"]
    S0 -- "Miss" --> S1A["Stage 1A · OpenAlex + Unpaywall<br/>(Keep Unpaywall for MDPI & Elsevier)"]
    S1A --> S1B["Stage 1B · Public OA & Mirrors<br/>PMC · Copernicus · Frontiers · IRs<br/>(Optional Grey Sweep if Authorized)"]
    S1B -- "Institutional Tail" --> S2A["Springer Nature<br/>Direct NIC HTTP"]
    S1B -- "Institutional Tail" --> S2B["Wiley TDM<br/>Serial >=10.2s"]
    S1B -- "Institutional Tail" --> S2C["Elsevier / T&F<br/>127.0.0.1 Forwarder + CDP"]
    S0 & S1B & S2A & S2B & S2C --> GATE["5-Layer Zero-Trust Gate<br/>FileLock + .tmp -> os.replace"]
```

<p align="center"><img src="assets/readme/funnel_yield.png" alt="Illustrative funnel yield across a 10,000-DOI corpus" width="96%"></p>

---

## Module-by-Module Usage

### 1. Funnel Ordering & Pre-Triage ([`batch-funnel-and-pacing.md`](references/batch-funnel-and-pacing.md))
- **Content-Addressed Slots**: Normalize DOIs (`norm_doi`) and check `<store>/<sha256[:20]>/paper.pdf` across local and sibling repositories before any network call.
- **Unpaywall Retention Rule**: Even after OpenAlex batch lookups (`45 DOIs/req`), always query Unpaywall for **`10.3390/` (MDPI)** and **`10.1016/` (Elsevier)** to discover PMC, EuropePMC, and institutional repository mirrors.
- **Strict Authorization Scope**: When `legal_only` or `scihub_enabled=false` is requested, downstream runners never re-enable grey sources.

### 2. Physical-NIC Proxy Isolation ([`scripts/direct_nic_forwarder.py`](scripts/direct_nic_forwarder.py))
When a host VPN/TUN (`198.18.0.0/15` Fake-IP) is active, **never alter system proxy settings**:

```bash
# Terminal 1: Start loopback-only, zero-TLS-interception forwarder bound to physical NIC en0
python scripts/direct_nic_forwarder.py --host 127.0.0.1 --port 18080 --bind-iface en0

# Terminal 2: Launch isolated debugging Chrome with native TLS fingerprint via institutional egress IP
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir=/tmp/paperget_chrome_profile \
  --remote-debugging-port=9222 \
  --proxy-server=http://127.0.0.1:18080 \
  --proxy-bypass-list="localhost,127.0.0.1,[::1]"
```

### 3. Publisher Pacing & Circuit-Breaker Matrix ([`institutional-hidden-download.md`](references/institutional-hidden-download.md) · [`wiley-tdm.md`](references/wiley-tdm.md))

| Publisher / Channel | Concurrency & Pacing | Critical Rules |
| :--- | :--- | :--- |
| **Elsevier (ScienceDirect)** | 1 hidden tab, `12s + 0~3s` | **No plain HTTP (even Gold OA)**; pause on first human gate -> continue via CDP hidden tab (`Target.createTarget` with `hidden=true`); `Fetch.getResponseBody >= 240s` (`160 MB` max); **destroy & rebuild target + WS immediately on timeout**; match `/pii/<CURRENT_PII>/pdfft` strictly; count `openAccess=true` before `IPRANGE` |
| **Wiley (TDM + Hidden)** | 1 serial worker **`>= 10.2s`** | Read `WILEY_TDM_CLIENT_TOKEN` from env only; **never globally trip on consecutive `403`s** from unsubscribed niche journals (halt only on repeated `401`); rescue **1963–2001 pure scans** via `doc.metadata["title"] >= 0.55` |
| **MDPI (`10.3390/`)** | Global mutex **`>= 10.0s`** | Rank PMC/IR mirrors before `mdpi.com`; 3 consecutive failures → **1800s cooldown**; any challenge page disables official `mdpi.com` for the run |
| **Mirrors / Grey Lanes** | `<= 3`/mirror, `25s` spacing | **Never solve or bypass CAPTCHA/Turnstile/Altcha**; single SQLite `wall_state` health store; separate `not_in_library*` from `SKIP-ROUTE` routing failures |

### 4. Five-Layer Zero-Trust Gate & Atomic FileLock ([`scripts/pdf_gate_and_lock.py`](scripts/pdf_gate_and_lock.py))

```python
from pathlib import Path
from scripts.pdf_gate_and_lock import validate_pdf, atomic_write_csv, doi_slot_path

pdf_path = doi_slot_path(Path("data/raw/papers"), "10.1002/hyp.1978.001")
metrics = validate_pdf(pdf_path, doi="10.1002/hyp.1978.001", title="Hydrological Processes in Mountain Catchments")
atomic_write_csv(Path("Result/doi_list.csv"), ["doi", "pdf_status"], rows)
```

> **On-Disk Authority Invariant**: Always audit corpus coverage against verified files on disk (`data/raw/papers/<sha256[:20]>/paper.pdf`), not mid-batch cached CSV columns.

---

## Case Studies & Tutorials

| Case | Scenario | Key Takeaways | Link |
| :--- | :--- | :--- | :--- |
| **Case 1** | 10k-DOI 3-stage funnel behind active Clash TUN | `--check-network`, Unpaywall retention, atomic `FileLock` commits | [`examples/case1_batch_funnel/`](examples/case1_batch_funnel/README.md) |
| **Case 2** | 15–40 MB ScienceDirect PDFs cascading timeouts | Loopback forwarder, `>=240s` CDP body capture, target+WS rebuild, `/pii/` filter | [`examples/case2_elsevier_cdp/`](examples/case2_elsevier_cdp/README.md) |
| **Case 3** | Wiley TDM false `403` shutdown & 1978 scan rejection | `403` vs `401` distinction, `>=10.2s` pacing, `doc.metadata["title"] >= 0.55` rescue | [`examples/case3_wiley_tdm/`](examples/case3_wiley_tdm/README.md) |

---

## Use as an AI Agent Skill

Invoke `$paperget` directly from Claude Code, Codex, or OpenCode:

> Use `$paperget` to audit `Result/doi_list.csv` and orchestrate a 3-stage PDF download funnel: keep Clash TUN running on host, bind physical `en0` via `direct_nic_forwarder.py`, and enforce 5-layer PDF validation + `FileLock` atomic ledger commits.

---

## The LitMine 3-Repo Stack

| Repo | Responsibility | Link |
| :--- | :--- | :--- |
| **`paperget`** *(this repo)* | 3-stage DOI funnel, physical-NIC proxy bypass, publisher pacing, 5-layer PDF gate | [GISWLH/paperget](https://github.com/GISWLH/paperget) |
| **`litmine`** | 3-layer ledger, offline OCR screening, ~93.7%-cached sub-agent dispatch & quota guard, Plotback loop & QC | [GISWLH/litmine](https://github.com/GISWLH/litmine) |
| **`plotback`** | Legend-aware scientific curve digitization with occluded spans kept empty | [GISWLH/plotback](https://github.com/GISWLH/plotback) |

---

## Compliance & Safety

- **Zero anti-bot/CAPTCHA bypass**: Automation stops immediately on any interactive verification wall and routes to visible human completion or cooldown.
- **Zero credential leakage**: Never echoes `WILEY_TDM_CLIENT_TOKEN`, cookies, API keys, or signed redirect URLs.
- **Strict authorization adherence**: `legal_only` runs never touch unofficial sources.

## Citation & License

```bibtex
@software{paperget_2026,
  author  = {GISWLH},
  title   = {paperget: Three-Stage Academic PDF Funnel, Physical-NIC Isolation and Zero-Trust Validation},
  version = {1.0.0},
  year    = {2026},
  url     = {https://github.com/GISWLH/paperget}
}
```

Released under the [MIT License](LICENSE). See [playbook.md](references/playbook.md) and [CITATION.cff](CITATION.cff).

<div align="center">

<a href="https://star-history.com/#GISWLH/paperget&Date"><img src="https://api.star-history.com/svg?repos=GISWLH/paperget&type=Date" alt="Star History Chart" width="540"></a>

<sub>If **paperget** saved your literature harvest from proxy & publisher headaches, a ⭐ helps others discover it.</sub>

</div>
