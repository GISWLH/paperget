---
name: paperget
description: "Use paperget for large-scale DOI-to-PDF acquisition funnels, single-paper or Zotero downloads (via optional scansci-pdf MCP), physical-NIC proxy bypass (IP_BOUND_IF + 127.0.0.1 forwarder), publisher pacing & cooldown rules, 5-layer PDF gate (including 1963-2001 scanned archive metadata title fallback), and FileLock + atomic os.replace ledger synchronization."
---

# PaperGet：DOI 到 PDF 获取与大规模批量漏斗规范

本技能覆盖两类场景：
1. **大规模文献挖掘批量下载**（DOI 总表 `Result/doi_list.csv` → 五重校验入库 `data/raw/papers/<sha256[:20]>/paper.pdf`）；
2. **单篇 / 检索 / 引文 / Zotero**（可选接入 `scansci-pdf` MCP 17 个高层工具）。

详细参考文档：
- **反爬与镜像健康铁律（修改反爬/嗅探/镜像代码前必读）**：[playbook.md](references/playbook.md)
- **批量漏斗、绕代理物理直连与冷却参数**：[batch-funnel-and-pacing.md](references/batch-funnel-and-pacing.md)
- **四家出版社机构内网订阅（静默隐藏页 + 可见兜底）**：[institutional-hidden-download.md](references/institutional-hidden-download.md)
- **Wiley TDM Key 配置与串行约束**：[wiley-tdm.md](references/wiley-tdm.md)
- **MCP 17 工具详细路由与 WebVPN 流程**：[workflow.md](references/workflow.md)

---

## 一、大规模 DOI 总表批量漏斗顺序（默认推荐）

面向数千至数万篇文献挖掘时，默认采用**「本地复用 → 公开 OA + 灰色渠道扫大盘 → 绕代理直连机构订阅补漏」**的三段式漏斗（若用户当次显式要求 `legal_only` 或 `scihub_enabled=false`，则跳过灰色渠道；绝不越权扩张来源授权）：

| 阶段 | 通道 | 默认执行规则 |
| :--- | :--- | :--- |
| **0. 本地复用** | 本库 + 兄弟库 | 按 `sha256(lower(norm_doi))[:20]` 检查本子项目及兄弟库（如 `do`/`evapo`/`chla`/`flux`/`groundwater`）的 `data/raw/papers/`，校验通过即复用（0 网络开销） |
| **1A. 元数据预分流** | OpenAlex + Unpaywall | OpenAlex 批量拉取（如 45 DOI/req）；未命中时由 Unpaywall 补充（**对 MDPI 与 Elsevier 保留 Unpaywall 查询**，以捕获 PMC / EuropePMC / 机构仓储镜像） |
| **1B. 公开 OA 与灰色源** | OA 直连 + Sci-Hub / LibGen | 先走开放仓储（PMC、arXiv、Copernicus、Frontiers、PLOS、IOP 等；第三方仓储优先于 MDPI 官方）；在允许灰源时，对未命中篇目走 **Sci-Hub + LibGen 限频直连扫大盘** |
| **2. 机构订阅补漏** | Springer / Wiley / Elsevier / T&F | 剩余高价值或灰源未收录文献，**绕开宿主机全局代理走物理网卡直连**（机构出口 IP）：<br>• **Springer Nature**：物理网卡直连机构 IP，普通 HTTP 下载 `/content/pdf/`<br>• **Wiley**：优先读取 `WILEY_TDM_CLIENT_TOKEN` 静默串行 TDM；未覆盖再走机构隐藏会话<br>• **Elsevier / Taylor & Francis**：全程停用出版社全文 API，走**直连调试 Chrome + 首次人类手动点击过墙 + 同一会话 CDP 隐藏页批量捕获** |

---

## 二、全程开代理下的“跳过代理直连机构网”

当宿主机开启 Clash TUN（`utun` Fake-IP `198.18.0.0/15`）或系统代理时，**严禁擅自关闭或修改宿主机全局代理设置**，必须做进程级直连隔离：

1. **HTTP 批量下载进程**（Springer、Wiley TDM、公开 OA、Sci-Hub）：
   - 启动时清除进程环境变量 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY` 并设 `trust_env=False`、`proxies={}`；
   - 在 macOS 上通过 `IP_BOUND_IF`（`setsockopt IPPROTO_IP, 25`）将 DNS 查询（走物理网卡 DHCP 校园 DNS）与 TCP Socket 直接绑定物理网卡（默认 `en0`），开跑前自检真实机构出口 IP。
2. **Elsevier / 出版商调试浏览器**：
   - 启动仅绑定 `127.0.0.1:<port>`、出站经物理网卡 `en0` 直连的本地轻量 `HTTP/CONNECT` 转发器（如 [`scripts/direct_nic_forwarder.py`](scripts/direct_nic_forwarder.py)，零 TLS 拦截）；
   - 为独立持久化 profile 的调试 Chrome 传入 `--proxy-server=http://127.0.0.1:<port> --proxy-bypass-list="localhost,127.0.0.1,[::1]"`，既保持原生浏览器 TLS 指纹，又确保出站走机构真实 IP。

---

## 三、各出版社与渠道专属防坑与冷却规则

### 1. Elsevier（ScienceDirect）四大铁律
- **必须走真实浏览器**：ScienceDirect 对纯 HTTP 请求（**含其自家 Gold OA 文章**）一律返回 `403 Security Challenge`，不可复用纯 HTTP 脚本硬抓，应直接分流至机构调试 Chrome 通道。
- **首次人工点击 + 后台隐藏页续跑**：首次进入遇到 Cloudflare / `Are you a robot?` 验证墙或登录页时，立即停止自动试探并提示用户在可见官方标签页手动完成验证（绝不自动破解或绕过验证码）；授权生效后，在同一会话中用 CDP `Target.createTarget({url:"about:blank", hidden:true, background:true})` 创建隐藏工作页后台串行抓取（约 12–15 秒/篇，禁止 `Page.bringToFront` / `Target.activateTarget`）。若用户当次明确禁止前台，保存断点并暂停。
- **大体积 PDF（15–40 MB）防连锁超时**：校园网单连接下高清图幅 PDF 常需 60–180 秒；`Fetch.getResponseBody` 超时须设为 **`>= 240s`**（外层捕获 `>= 270s`，单篇体积上限 `>= 160 MB`）。**一旦发生捕获超时或异常，必须立即关闭并重建隐藏 target 与 CDP WebSocket**（否则在途大响应会堵塞后续所有 DOI 形成连锁 `pdf_capture_timeout`）；单篇捕获完成后立即导回 `about:blank` 释放内存，并每 20–30 篇周期性重建隐藏 target。
- **过滤侧边栏推荐链接与区分 OA**：页面 DOM 中 `/pdfft` 会混入侧边栏推荐文章的其他 PII，构造或拦截 PDF 入口时必须严格匹配当前文章自身 `/pii/<PII>/pdfft`；机构 IP 下 OA 文章同样带 `accessType=IPRANGE`，须先判 `openAccess=true` / `openArchive=true` 标为 OA，其余才记为机构订阅。

### 2. Wiley（TDM Key + 老扫描刊校验）
- **统一环境变量与严格串行**：从环境变量 `WILEY_TDM_CLIENT_TOKEN` 读取密钥，**绝不写入技能、日志、台账、异常信息或重定向 URL**。**严格单 worker 单流串行，请求间隔 `>= 10.2s`（含重试）**，不得多开进程共享额度，也不得用代理/IP 轮换绕过限制；遇 `429` 按 `Retry-After` 等待。
- **禁止因无订阅小刊连续 403 触发全局熔断**：部分小刊/边缘刊无订阅返回 `403` 属文章级权限边界，只记单篇未命中并保留脱敏响应证据，**不得因连续 403 熔断跳过后续有订阅的主力大刊**（仅当连续 `401` 确认 token 失效或服务中断时才停机）。
- **早期纯图像扫描老刊（如 1963–2001）防误杀**：老刊归档 PDF 前 3 页可提取字符数常为 0，不能直接因正文无字拒收。仅当满足**非加密、`>= 2` 页、前 3 页提取文本 `< 120` 字符且包含 `>= 2` 张扫描图像**时，允许回退核验 `doc.metadata["title"]` 与预期题名词覆盖率 `>= 0.55` 作为零误报补充身份判据（普通文本 PDF 仍执行严格正文校验）。
- 完整配置与回退机构浏览器步骤见 [wiley-tdm.md](references/wiley-tdm.md)。

### 3. MDPI（`10.3390/`）冷却与防封规则
- **第三方 OA 镜像优先**：整理候选下载 URL 时，将 PMC / EuropePMC / 机构仓储等第三方镜像排在最前，官方 `mdpi.com` 排在最后。
- **全局互斥串行 + 冷却 + 长熔断**：请求官方 `mdpi.com` 必须加全局互斥锁（单并发串行）并保持固定冷却间隔（默认 `>= 10s`，可通过 `--mdpi-cooldown` 配置）；连续 3 次请求失败立即熔断冷却 **30 分钟（1800s）**；一旦返回反爬/人机验证页（`challenge` / CAPTCHA），**当次永久停用官方 `mdpi.com` 通道**，绝不硬撞。

### 4. 灰色源（Sci-Hub / LibGen）与反爬红线
- **严禁破解/绕过人机验证**：绝不用脚本、OCR、PoW 脚本或无头点击去求解/绕过任何 CAPTCHA、Turnstile、Altcha 或“验证您是真人”门槛；遇到任何互动或反爬验证墙即停机冷却或交由人类在可见浏览器处理（见 [playbook.md](references/playbook.md)）。
- **镜像健康唯一存储**：全部状态写入 `domain_db` 的 `wall_state` 表，禁止重造平行的内存 dict 或 JSON 状态缓存。
- **区分真缺失与路由故障**：worker 侧用引擎 `fail_notes` 区分：`not_in_library*`（含带括号限定词）说明已打开文章页确实未收录，可记未命中；`structural_homepage` / `challenge_*` / `network(...)` / `http_4xx` 说明路由或墙故障，记 `SKIP-ROUTE` 保留在待扫队列并触发熔断休息，避免把路由故障记成几百条“库里没有”。

---

## 四、PDF 零信任入库校验与多路并发台账锁

参考可运行模块：[`scripts/pdf_gate_and_lock.py`](scripts/pdf_gate_and_lock.py)。

1. **五重入库校验**（不通过绝不进 `data/raw/papers/`）：
   - 文件头 `%PDF-`，大小 **`20 KB <= size <= 160 MB`**；
   - PyMuPDF 可正常打开、非加密、`>= 2` 页；
   - 剔除人机验证页/HTML viewer 误存文本（`verify you are human` / `just a moment...` / `are you a robot` / `security challenge`）；
   - 身份核验：前 3 页匹配规范化 DOI 或题名词覆盖（防灰源 `stale-capture bleed` 跨 DOI 串文件），老扫描刊走上文元数据标题补充判据（`>= 0.55`）；
   - 计算并记录真实 `sha256`、`pages`、`bytes`、`source`。
2. **磁盘文件为唯一覆盖权威**：增量回写中途必然滞后，审计“已下载多少 / 还剩多少”必须以 `data/raw/papers/<sha256[:20]>/paper.pdf` 磁盘实存校验文件为准。
3. **多路并发锁与原子闭环**：Wiley TDM 与 Elsevier 隐藏页等后台补采并发运行时，回写 `Result/doi_list.csv`、`downloaded_pdf_manifest.csv`、`funnel_audit.csv` 与同步 `PDF_*.md` 必须各自独立持有 `FileLock`（严禁嵌套加锁防止死锁），并严格走 `.tmp -> os.replace` 原子替换。

---

## 五、单篇 / 检索 / 引文 MCP 路由（17 个工具）

当任务是单篇下载、关键词文献检索、引文导出或推入 Zotero 时，按意图调用 `scansci-pdf` MCP 工具（工具细节见 [workflow.md](references/workflow.md)）：
- 检索/发现：`scansci_pdf_find`、`scansci_pdf_search`、`scansci_pdf_expand_citations`、`scansci_pdf_parse_list`；
- 校验与 OA 解析：`scansci_pdf_prepare_queue(action="verify"|"resolve_oa"|"full")`；
- 单篇/小批下载：`scansci_pdf_download`（支持 `strategy="fastest"|"oa_first"|"scihub_first"|"scihub_only"|"legal_only"`）；`scansci_pdf_batch_download`；
- 导出与诊断：`scansci_pdf_citation`、`scansci_pdf_zotero_push`、`scansci_pdf_diagnostics`、`scansci_pdf_channel_status`、`scansci_pdf_login`、`scansci_pdf_tor`。

**安全边界**：任何时候不回显 API key、token、cookies、代理凭据或带签名重定向 URL；不向未授权流程擅自导入 cookies 或修改全局网络配置。
