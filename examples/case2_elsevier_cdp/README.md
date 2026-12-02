# Case 2: Recovering Large Elsevier PDFs Under Active Clash TUN via Local Forwarder + CDP Hidden Tab

> **Why this fails in naive scripts**: Pure HTTP requests to ScienceDirect (including Gold OA articles!) return `403 Security Challenge`, host TUN proxies replace institutional egress IPs with proxy/Fake-IP exits, and 15–40 MB PDFs choke `Fetch.getResponseBody` on slow connections.

---

## Step 1 — Start the Physical-NIC Loopback Forwarder

Run the zero-TLS-interception forwarder bound strictly to `127.0.0.1:18080`:

```bash
python3 scripts/direct_nic_forwarder.py --host 127.0.0.1 --port 18080 --bind-iface en0
```

## Step 2 — Launch Debugging Chrome Against the Loopback Forwarder

Start an isolated persistent Chrome profile pointing through `127.0.0.1:18080` so Chrome keeps its native TLS fingerprint while exiting directly via your physical institutional NIC:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --user-data-dir=/tmp/paperget_elsevier_profile \
  --remote-debugging-port=9222 \
  --proxy-server=http://127.0.0.1:18080 \
  --proxy-bypass-list="localhost,127.0.0.1,[::1]"
```

## Step 3 — First-Time Human Gate + Silent CDP Hidden Target Rules

1. Open one visible ScienceDirect page in this Chrome session. If a Cloudflare / `"Are you a robot?"` check appears, **stop automation and let a human complete it manually** once in the visible tab.
2. Once authorized, reuse the same browser context via CDP hidden background tab (`Target.createTarget({url:"about:blank", hidden:true, background:true})`), **never calling `Page.bringToFront`**.
3. Follow the four Elsevier reliability invariants:
   - **Strict PII match**: Filter `/pdfft` URLs strictly against `/pii/<CURRENT_PII>/pdfft` so sidebar recommended articles are never downloaded by mistake.
   - **OA vs Institutional accounting**: Flag `openAccess=true` / `openArchive=true` as OA even when `accessType=IPRANGE` is also present.
   - **Large-PDF timeout (>= 240s)**: Set `Fetch.getResponseBody >= 240s` (outer capture `>= 270s`, max size `160 MB`).
   - **Timeout = Destroy & Rebuild**: On any `Fetch.getResponseBody` timeout, **immediately close and recreate both the hidden target and CDP WebSocket** to clear stuck in-flight streams, and recycle the hidden target every 20–30 papers.
