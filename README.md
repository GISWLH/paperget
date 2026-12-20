<div align="center">

<img src="assets/brand/banner.svg" alt="paperget — DOIs in. Verified PDFs out." width="100%">

### 从万篇 DOI 总表到五重校验入库 PDF：物理网卡直连隔离、出版社防封节奏与零信任台账闭环。

[![CI](https://github.com/GISWLH/paperget/actions/workflows/ci.yml/badge.svg)](https://github.com/GISWLH/paperget/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-142723)
![License](https://img.shields.io/badge/license-MIT-84cc16)
[![Agent Skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex-0284c7)](SKILL.md)
[![Suite](https://img.shields.io/badge/suite-paperget%20%C2%B7%20litmine%20%C2%B7%20plotback-10b981)](#科研文献挖掘全家桶)

**简体中文** · [English](README.en.md)

[快速开始](#快速开始) · [三段式漏斗](#三段式批量漏斗) · [模块用法详解](#模块用法详解) · [实战教学案例](#实战教学案例) · [Agent 技能接入](#在-ai-agent-中使用) · [边界与合规](#安全与合规边界)

<table>
  <tr>
    <td align="center" width="200"><img src="assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>paperget</b><br><sub>获取并校验 PDF</sub></td>
    <td align="center" width="200"><a href="https://github.com/GISWLH/litmine"><img src="https://raw.githubusercontent.com/GISWLH/litmine/main/assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>litmine</b></a><br><sub>从论文提取数据</sub></td>
    <td align="center" width="200"><a href="https://github.com/GISWLH/plotback"><img src="https://raw.githubusercontent.com/GISWLH/plotback/main/assets/brand/logo-compact.png" width="44" height="44" alt=""><br><b>plotback</b></a><br><sub>从曲线还原数据</sub></td>
  </tr>
</table>

</div>

---

做千篇乃至万篇规模的科研文献挖掘，真正的瓶颈从来不是写一个 `requests.get()`——而是：**Clash TUN 开启后校园网 IP 失效、ScienceDirect 静默返回 403 或大文件超时级联阻塞、Wiley 小刊 403 误熔断主力大刊、1963–2001 老扫描刊被“零正文字符”误杀、多路后台脚本并发写坏 `doi_list.csv`**。

**paperget** 将真实万篇工程踩坑沉淀为开箱即用的 **AI Agent 技能（[`SKILL.md`](SKILL.md)）+ 独立伴随工具库**，让 Agent 与科研脚本在零篡改宿主机全局网络的前提下，稳定把 DOI 总表变成磁盘可审计、哈希唯一的 `paper.pdf`。

<table>
<tr>
<td width="33%" valign="top">

**🔀 三段式批量漏斗**<br>
本地与兄弟库 `sha256[:20]` 零开销复用 → OpenAlex + Unpaywall 分流与 OA/镜像扫大盘 → 机构订阅精准补漏。

</td>
<td width="33%" valign="top">

**🌐 物理网卡直连隔离**<br>
宿主机全程开 Clash TUN（Fake-IP `198.18.0.0/15`）也能不关代理：Python 走 `IP_BOUND_IF`（`en0`），调试 Chrome 走本地 `127.0.0.1` 透传转发器。

</td>
<td width="33%" valign="top">

**🛡️ 出版社专属防坑矩阵**<br>
Elsevier 首次人类点墙 + `>=240s` CDP 隐藏页；Wiley `>=10.2s` 串行且禁 403 熔断；MDPI 第三方优先 + `1800s` 长冷却。

</td>
</tr>
<tr>
<td valign="top">

**🔍 五重零信任 PDF 入库门**<br>
校验 `%PDF-`、`20KB–160MB`、非加密 `>=2` 页、剔除验证页文本、DOI/题名防串篇，并保留 1963–2001 纯扫描件元数据救回通道。

</td>
<td valign="top">

**🔒 并发 FileLock 原子回写**<br>
Wiley TDM 与 Elsevier 隐藏页并发运行时，独立 `FileLock`（严禁嵌套）+ `.tmp -> os.replace` 保证台账零损坏。

</td>
<td valign="top">

**🔌 兼容 17 工具 MCP 路由**<br>
轻量单篇检索、引文追踪、WebVPN 与 Zotero 推送无缝对接 `scansci-pdf` MCP，且严格守住 `legal_only` 授权红线。

</td>
</tr>
</table>

---

## 快速开始

```bash
git clone https://github.com/GISWLH/paperget.git && cd paperget
python3 -m venv .venv && source .venv/bin/activate
python -m pip install pytest pymupdf pillow matplotlib

# 1. 运行核心单元测试（Fake-IP 拦截、5 重校验、1963–2001 扫描件兜底、FileLock 原子替换）
python -m pytest -v

# 2. 自检宿主机物理网卡 en0 直连与 Fake-IP 拦截
python scripts/direct_nic_forwarder.py --bind-iface en0 --check-network
```

作为 **AI Agent 技能** 安装（支持 Claude Code / Codex / OpenCode / Antigravity）：

```bash
git clone https://github.com/GISWLH/paperget.git ~/.claude/skills/paperget
git clone https://github.com/GISWLH/paperget.git ~/.codex/skills/paperget
git clone https://github.com/GISWLH/paperget.git ~/.agents/skills/paperget
```

---

## 三段式批量漏斗

```mermaid
flowchart LR
    A["DOI 总表<br/>Result/doi_list.csv"] --> S0["Stage 0 · 本地/兄弟库复用<br/>sha256(norm_doi)[:20]"]
    S0 -- "未命中" --> S1A["Stage 1A · OpenAlex + Unpaywall<br/>(对 MDPI & Elsevier 保留查询)"]
    S1A --> S1B["Stage 1B · 公开 OA 与镜像大盘<br/>PMC · Copernicus · Frontiers · 合法仓储<br/>(仅授权时扫灰色源)"]
    S1B -- "剩余机构订阅尾队列" --> S2A["Springer Nature<br/>en0 直连 HTTP"]
    S1B -- "剩余机构订阅尾队列" --> S2B["Wiley TDM<br/>Token 串行 >=10.2s"]
    S1B -- "剩余机构订阅尾队列" --> S2C["Elsevier / T&F<br/>127.0.0.1 转发 + CDP 隐藏页"]
    S0 & S1B & S2A & S2B & S2C --> GATE["五重零信任 PDF 校验<br/>FileLock + .tmp -> os.replace"]
```

<p align="center"><img src="assets/readme/funnel_yield.png" alt="paperget 万篇级三段式漏斗各阶段典型收率示意" width="96%"></p>

---

## 模块用法详解

### 模块 1：三段式漏斗与元数据预分流（[`batch-funnel-and-pacing.md`](references/batch-funnel-and-pacing.md)）
- **Stage 0 零消耗复用**：统一执行 `norm_doi(doi)`（转小写、剥离 `https://doi.org/` 与尾部标点），按 `<store>/<sha256[:20]>/paper.pdf` 检查本库与兄弟研究库，校验通过直接复用。
- **Stage 1A 保留 Unpaywall 的关键细节**：即使 OpenAlex 已批量预分流，对 **MDPI（`10.3390/`）** 和 **Elsevier（`10.1016/`）** 也务必补查 Unpaywall，以捕获大量托管在 PMC / EuropePMC / 高校机构仓储（IR）中的合法绿色 OA 副本。
- **Stage 1B 与 `legal_only` 边界**：若任务明确指定 `legal_only` 或 `scihub_enabled=false`，严禁下层调度器私自开启灰色源。

### 模块 2：Clash TUN 并存下的物理网卡直连（[`scripts/direct_nic_forwarder.py`](scripts/direct_nic_forwarder.py)）
当宿主机开启 Clash TUN（接管 `utun` 并返回 `198.18.0.0/15` Fake-IP）时，**绝不关闭或修改宿主全局代理**，而是按通道隔离：

1. **Python HTTP 下载进程**：清除 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY`，置 `trust_env=False`，macOS 下以 `IP_BOUND_IF`（`setsockopt IPPROTO_IP, 25`）绑定 `en0` 并向物理网卡 DHCP DNS 直发查询，遇到 `198.18.0.0/15` 直接报错拦截。
2. **调试 Chrome 透传转发器**：
   ```bash
   # 终端 1：启动仅监听 127.0.0.1、零 TLS 解密、走物理网卡 en0 出站的转发器
   python scripts/direct_nic_forwarder.py --host 127.0.0.1 --port 18080 --bind-iface en0

   # 终端 2：启动独立持久化调试 Chrome（保留原生 TLS 指纹，走机构真实 IP）
   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
     --user-data-dir=/tmp/paperget_chrome_profile \
     --remote-debugging-port=9222 \
     --proxy-server=http://127.0.0.1:18080 \
     --proxy-bypass-list="localhost,127.0.0.1,[::1]"
   ```

### 模块 3：各出版社防坑与冷却参数表（[`institutional-hidden-download.md`](references/institutional-hidden-download.md) · [`wiley-tdm.md`](references/wiley-tdm.md)）

| 出版社 / 渠道 | 并发与间隔 | 关键防坑红线 |
| :--- | :--- | :--- |
| **Elsevier (ScienceDirect)** | 单隐藏 target，`12s + 0~3s` | **不可用纯 HTTP 硬抓（含 Gold OA）**；首次遇验证墙停机请人类在可见页点过，再复用同会话 CDP 隐藏页；`Fetch.getResponseBody >= 240s`（上限 `160 MB`），**超时立即销毁重建 target + WS**；严格过滤 `/pii/<PII>/pdfft` 防抓侧边栏推荐文；先判 `openAccess=true` 再记 `IPRANGE` 订阅 |
| **Wiley (TDM + 隐藏页)** | 严格单线程 **`>= 10.2s`** | 读取环境变量 `WILEY_TDM_CLIENT_TOKEN`（永不写进日志/台账）；**严禁因小刊无订阅连续 `403` 触发全局熔断**（仅连续 `401` 停机）；**1963–2001 纯扫描老刊**满足 `< 120` 字且 `>= 2` 图时核验 `doc.metadata["title"] >= 0.55` 放行 |
| **MDPI (`10.3390/`)** | 全局互斥串行 **`>= 10.0s`** | 第三方仓储 URL 永远排在 `mdpi.com` 前面；连续 3 次失败冷却 **1800s**；遇反爬/人机验证页当次**永久停用**官方 `mdpi.com` |
| **Sci-Hub / 公共镜像** | 单镜像 `<= 3`，墙间隔 `25s` | 绝不自动破解/绕过 CAPTCHA；状态统一入 `domain_db.wall_state`；区分 `not_in_library*`（真缺失）与 `SKIP-ROUTE`（路由/墙故障） |

### 模块 4：五重零信任 PDF 校验与 FileLock 原子写入（[`scripts/pdf_gate_and_lock.py`](scripts/pdf_gate_and_lock.py)）

```python
from pathlib import Path
from scripts.pdf_gate_and_lock import validate_pdf, atomic_write_csv, doi_slot_path

pdf_path = doi_slot_path(Path("data/raw/papers"), "10.1002/hyp.1978.001")
metrics = validate_pdf(
    pdf_path,
    doi="10.1002/hyp.1978.001",
    title="Hydrological Processes in Mountain Catchments",
)
# 返回 sha256, bytes, pages, doi_on_opening_pages, title_word_coverage, identity_method
atomic_write_csv(Path("Result/doi_list.csv"), ["doi", "pdf_status"], rows)
```

> **磁盘文件权威原则**：增量写回中途台账必然滞后，审计已下载数量永远以 `data/raw/papers/<sha256[:20]>/paper.pdf` 磁盘实存校验文件为准。

### 模块 5：单篇 / 检索 / 引文 MCP 17 工具路由（[`workflow.md`](references/workflow.md)）
单篇或数十篇以内的轻量任务直接路由 `scansci-pdf` MCP：`scansci_pdf_find` / `scansci_pdf_search` / `scansci_pdf_expand_citations` / `scansci_pdf_parse_list` / `scansci_pdf_prepare_queue` / `scansci_pdf_download` / `scansci_pdf_batch_download` / `scansci_pdf_citation` / `scansci_pdf_zotero_push` / `scansci_pdf_login` / `scansci_pdf_diagnostics` 等。

---

## 实战教学案例

| 案例 | 场景与痛点 | 你将学到什么 | 教程入口 |
| :--- | :--- | :--- | :--- |
| **Case 1** | Clash TUN 开启下运行 10,000 篇 DOI 漏斗 | `--check-network` 验证物理网卡出口 + Stage 0/1/2 分流 + `FileLock` 写回 | [`examples/case1_batch_funnel/`](examples/case1_batch_funnel/README.md) |
| **Case 2** | ScienceDirect 大体积高清 PDF（15–40 MB）频发级联超时 | `127.0.0.1` 透传转发器 + 首次人类过墙 + `>= 240s` CDP 超时重建 + `/pii/` 过滤 | [`examples/case2_elsevier_cdp/`](examples/case2_elsevier_cdp/README.md) |
| **Case 3** | Wiley TDM 被边缘小刊 403 误熔断 & 1978 年老扫描刊被拒收 | 区分 403 与 401 停机边界 + `doc.metadata["title"] >= 0.55` 零误报救回 | [`examples/case3_wiley_tdm/`](examples/case3_wiley_tdm/README.md) |

---

## 在 AI Agent 中使用

将仓库软链或克隆到你的 Agent 技能目录后，直接自然语言指令即可触发规范：

> 用 `$paperget` 清洗 `Result/doi_list.csv` 并规划三段式下载漏斗：宿主机开着 Clash TUN，请使用 `direct_nic_forwarder.py` 绑定物理网卡 `en0` 直连机构网，严格用 `pdf_gate_and_lock.py` 做五重入库校验和原子台账同步。

---

## 科研文献挖掘全家桶

| 模块仓库 | 核心职责 | 入口 |
| :--- | :--- | :--- |
| **`paperget`** *(本仓库)* | DOI 总表三段式漏斗、物理网卡直连隔离、出版社节奏、5 重 PDF 校验 | [GISWLH/paperget](https://github.com/GISWLH/paperget) |
| **`litmine`** | 3 层统一总表、0-Token 预筛与离线 OCR、~93.7% 缓存子 Agent 派发与配额护栏、Plotback 闭环与终审 | [GISWLH/litmine](https://github.com/GISWLH/litmine) |
| **`plotback`** | 论文曲线高保真数字化、精细图例遮罩、遮挡留空与像素级对比证据 | [GISWLH/plotback](https://github.com/GISWLH/plotback) |

---

## 安全与合规边界

- 任何情况下**绝不自动求解或绕过 CAPTCHA / Turnstile / Anti-bot 验证墙**；
- 绝不在技能文档、日志、台账或错误栈中回显 API key、`WILEY_TDM_CLIENT_TOKEN`、cookies 或带签名重定向 URL；
- 用户显式指定 `legal_only` 时严格仅使用开放获取与合法机构订阅通道。

## 引用与许可

```bibtex
@software{paperget_2026,
  author  = {GISWLH},
  title   = {paperget: Three-Stage Academic PDF Funnel, Physical-NIC Isolation and Zero-Trust Validation},
  version = {1.0.0},
  year    = {2026},
  url     = {https://github.com/GISWLH/paperget}
}
```

采用 [MIT License](LICENSE) 开源。[反爬作战手册](references/playbook.md) · [CITATION.cff](CITATION.cff)

<div align="center">

<a href="https://star-history.com/#GISWLH/paperget&Date"><img src="https://api.star-history.com/svg?repos=GISWLH/paperget&type=Date" alt="Star History Chart" width="540"></a>

<sub>如果 **paperget** 帮你少踩了几十个出版社与代理的坑，欢迎点一颗 ⭐ 支持！</sub>

</div>
