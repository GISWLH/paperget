# 大规模 DOI 总表下载漏斗与冷却参数参考

本文件沉淀自大规模跨学科文献挖掘的工程实战细节，供搭建、调试或接续各子项目下载管线时复用。

---

## 1. 三段式批量漏斗标准顺序

1. **Stage 0 — 本地与兄弟库复用**
   - 主键统一：`norm_doi(doi)` 小写并剥离 URL 前缀及尾部标点；
   - 存储槽位：`data/raw/papers/<sha256(norm_doi)[:20]>/paper.pdf`；
   - 先查本子项目，再查兄弟子项目已校验仓库，命中且通过五重 `validate_pdf` 即直接复制或硬链接入库，0 网络消耗。

2. **Stage 1 — 元数据预分流 + 公开 OA 与灰色源先行**
   - **OpenAlex 批量预分流**（如 45 DOIs/batch）获取 `is_oa`、最佳 OA PDF URL、期刊名与发表年份；
   - **Unpaywall 补充回退**：OpenAlex 未命中时查询 Unpaywall；**必须对 MDPI（`10.3390/`）与 Elsevier（`10.1016/`）保留 Unpaywall 查询**，否则会漏掉大量在 PubMed Central（PMC）、EuropePMC 或高校机构仓储（IR）里托管的合规 OA 镜像；
   - **OA 直连优先级**：PMC / EuropePMC / NIH PMC OA API / Copernicus / Frontiers / PLOS / IOP / JLS / 第三方 IR；对 MDPI 将第三方仓储排在官方 `mdpi.com` 之前；
   - **灰色源先行（Sci-Hub + LibGen）**：仅在允许灰源的前提下（非 `legal_only`），紧接 OA 对未命中篇目先扫一轮灰源大盘，大幅削减需要走机构订阅或慢速浏览器通道的残余队列。

3. **Stage 2 — 机构订阅渠道殿后补漏**
   - **Springer Nature**（`10.1007/`、`10.1023/`、`10.1134/`、`10.1186/`、`10.1038/` 等）：物理直连机构 IP 后普通 HTTP 直接获取 `/content/pdf/`；
   - **Wiley**（`10.1002/`、`10.1029/`、`10.1111/`、`10.1577/` 等，注意 `10.1007/` 是 Springer 不是 Wiley）：优先用 `WILEY_TDM_CLIENT_TOKEN` 串行抓（见 [wiley-tdm.md](wiley-tdm.md)），未覆盖部分再转机构授权浏览器隐藏页；
   - **Elsevier / Taylor & Francis**：从首轮纯 HTTP 漏斗中跳过并落入 `requires_institutional_browser` 审计清单，统一交由直连独立 Chrome 隐藏页补采管线（见 [institutional-hidden-download.md](institutional-hidden-download.md)）。

---

## 2. 宿主机开启 Clash TUN 时的物理网卡直连隔离

宿主机运行 Clash TUN（`utun` 接管流量并分配 `198.18.0.0/15` Fake-IP）时，不得更改宿主机全局代理配置，按通道分别隔离：

### 2.1 Python HTTP 脚本（`IP_BOUND_IF` + 物理网卡 DNS）
- 在 `import requests` 之前清理进程内 `HTTP_PROXY`、`HTTPS_PROXY`、`ALL_PROXY`（大小写全清），并在 `Session` 上置 `session.trust_env = False`、`session.proxies = {}`；
- macOS 通过 `socket.if_nametoindex("en0")` 与 `sock.setsockopt(socket.IPPROTO_IP, 25, struct.pack("I", iface_idx))`（BSD `IP_BOUND_IF = 25`）把 TCP/UDP Socket 绑定到物理网卡；
- DNS 解析绕开系统 Fake-IP，直接向物理网卡的 DHCP 校园 DNS 服务器发 UDP/TCP DNS 查询，若返回 `198.18.0.0/15` 网段则判为 Fake-IP 泄漏并报错拦截；
- 启动下载前运行 `--check-network` 核验出口确认为真实机构 IP（例如机构 CIDR `203.0.113.0/24`）。

### 2.2 Elsevier / 出版商调试 Chrome（本地物理网卡转发器）
- 启动轻量级本地 `HTTP/CONNECT` 转发器，**仅监听 `127.0.0.1:<port>`**，对 `CONNECT host:port` 经 `IP_BOUND_IF` + 物理网卡 DNS 直连远端并原样透传加密字节流（零 TLS 解密/中间人，保持 Chrome 原生 TLS 指纹）；
- 独立启动带专属持久化 `--user-data-dir` 与 `--remote-debugging-port=9222` 的 Chrome，传参：
  ```bash
  --proxy-server=http://127.0.0.1:18080 \
  --proxy-bypass-list="localhost,127.0.0.1,[::1]"
  ```
- 参考实现：[scripts/direct_nic_forwarder.py](../scripts/direct_nic_forwarder.py)。

---

## 3. 各渠道冷却、并发与熔断参数对照表

| 渠道 | 并发上限 | 请求冷却/间隔 | 失败熔断与重试 | 遇验证墙动作 |
| :--- | :--- | :--- | :--- | :--- |
| **Wiley TDM API** | **1（严格串行）** | `>= 10.2s`（含重试） | `429` 按 `Retry-After`；**禁止连续 403 全局熔断**（小刊无权限只记单篇）；仅连续 `401` 停机 | 停该篇，记录脱敏响应，必要时转机构浏览器 |
| **MDPI (`mdpi.com`)** | **1（全局互斥锁）** | `>= 10.0s`（可配） | 连续 3 次失败 → **冷却 1800s（30 分钟）** | **当次永久停用**官方 `mdpi.com`，仅保留第三方镜像 |
| **Elsevier 隐藏页** | **1（单隐藏 target）** | `12s + 0~3s` 随机抖动 | `Fetch.getResponseBody >= 240s`（总捕获 `>= 270s`）；超 8 次连续非墙失败停机；**超时即销毁重建 target + WS** | 立即停机退出，可开 1 个可见 tab 通知用户手动点击 |
| **Springer Nature** | 4 信号量 | `>= 0.6s` | 普通 HTTP 瞬时错误有限重试 | 记录挑战证据并跳过 |
| **Frontiers / JLS** | 2 信号量 | 礼貌间隔 | 瞬时网络有限重试 | 停用验证域名 |
| **Sci-Hub / 灰源** | 每镜像 `<= 3` | `_WALL_MIN_SPACING_SEC = 25s` | 撞墙冷却 `90s × 3`（上限 `900s`）；结构坏死冷却 `7200s`（2h）；区分 `not_in_library*` vs `SKIP-ROUTE` | **绝不破解/绕过任何 CAPTCHA 或互动验证**，停机冷却或切人类可见标签 |

---

## 4. 校验放行规则与并发台账守恒

### 4.1 扫描件老刊补充校验（Wiley / 历史期刊）
针对 1963–2001 等早期纯扫描版 PDF（正文无文本层）：
- 前提：PDF 非加密、页数 `>= 2`、前 3 页可提取正文字符数 **`< 120`** 且前 3 页包含 **`>= 2` 张图像**；
- 判据：比对 `doc.metadata["title"]` 与台账预期 `title` 的词覆盖率 **`>= 0.55`** 才允许入库（`identity_method="pdf_metadata_title_scanned"`），标题缺失或不匹配一律拒绝；
- **硬限制**：普通含文本层的 PDF 不得放宽正文 DOI/标题校验门禁。

### 4.2 多路并发写台账与不变量
当 Wiley TDM、Elsevier 隐藏页等多路后台恢复进程同时运行并向共享台账写回结果时：
- 每份共享文件必须独立持锁（例如 `.doi_list.lock`、`downloaded_pdf_manifest.csv.lock`、`funnel_audit.csv.lock`、`.status_sync.lock`），**严禁跨锁嵌套**；
- 所有 CSV 写入走 `*.tmp` + `os.replace` 原子替换；
- 回写前二次检查本地已校验槽位，防止两路重复抓取同篇；
- 定期校验全局不变量：`downloaded + funnel_audit == total_dois`、`zero_duplicate_manifest_dois == true`、`valid_pdfs == studied + not_studied`。参考实现：[scripts/pdf_gate_and_lock.py](../scripts/pdf_gate_and_lock.py)。
