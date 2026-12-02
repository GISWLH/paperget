# 四家出版社机构内网订阅：静默优先，必要时人工验证

## 核心架构与权限边界

针对 **Elsevier、Wiley、Springer Nature、Taylor & Francis** 四大主流出版社的机构内网订阅下载，确立以下默认路线：
- **Wiley** 为默认启用全文 API（`WILEY_TDM_CLIENT_TOKEN`）的例外；未命中或未配置 token 时沿用机构会话路线。
- **Elsevier、Springer Nature、Taylor & Francis** 全程停用出版社全文 API（不自动配置或尝试 developer key / `insttoken`），优先机构出口 IP 或授权浏览器会话；元数据检索 API（OpenAlex / Crossref / Unpaywall）不受此限制。

| 出版社 | 推荐成功链路 | 典型权限证据与注意事项 |
|---|---|---|
| **Elsevier** | 独立持久化调试 Chrome + 首次人类过墙 + 同会话 CDP 隐藏页拦截 `/pii/<PII>/pdfft` | 须先判 `openAccess=true` / `openArchive=true` 归为 OA，其余 `accessType=IPRANGE` 归为机构订阅 |
| **Wiley** | 优先 `WILEY_TDM_CLIENT_TOKEN` 串行抓（`>= 10.2s`）；未覆盖转授权会话隐藏页 `/doi/pdf/` → `/doi/pdfdirect/` | 区分 Full Access 订阅与 Open Access / CC 许可 |
| **Springer Nature** | 物理网卡直连机构 IP 后普通 HTTP 下载 `/content/pdf/`（无需浏览器/key） | 核对页面 `isAccessibleForFree=false` 与机构授权标识 |
| **Taylor & Francis** | 授权 Chrome 会话的同会话隐藏页面 `/doi/pdf/` | 区分机构 Full access 与 OA/CC |

---

## 默认链路与操作规范

1. **检查机构网络与持久化调试端点**：
   - 不导出/复制 cookies，不伪造 Institutional Token；
   - 不把“身处校园网/内网”直接等同于全刊有订阅，必须逐篇核对返回 PDF 字节与身份校验。
2. **先静默、遇墙停机提示人工**：
   - 能走普通 HTTP（如 Springer）则无需开浏览器；需要浏览器指纹时连接持久化调试 Chrome；
   - 遇到 Cloudflare / `Are you a robot?` 验证墙或登录页时，立即记录 `needs_human_verification` / `login_required` 并通知用户在可见官方标签页手动点过一次；**绝不自动破解或点击绕过验证码**；若当次要求全程禁止前台，保持断点暂停。
3. **CDP 隐藏工作页协议**：
   - 人类在官方页授权成立后，使用 `Target.createTarget({url:"about:blank", hidden:true, background:true})` 创建隐藏工作页；
   - **禁止调用 `Page.bringToFront` 或 `Target.activateTarget`**；不干扰用户现有标签，不为每篇重新启动浏览器进程；
   - 开启 Fetch 响应拦截后，必须先异步触发导航并即时处理暂停响应，防止主文档与 Fetch 自锁超时。

---

## 大体积 PDF 捕获与宿主机代理并存要点

- **大体积 PDF（15–40 MB）防连锁超时**：校园网单连接实测常见 170–400 KB/s，高清多图 PDF 耗时可达 60–180 秒。
  - `Fetch.getResponseBody` 超时必须设为 **`>= 240s`**（外层单篇捕获超时 `>= 270s`，单篇上限 `>= 160 MB`）；
  - **一旦发生超时或异常，必须立即关闭并销毁隐藏 target 与 CDP WebSocket 并重建**，否则在途未完成响应会堵塞后续 DOI 形成连锁 `pdf_capture_timeout`；
  - 单篇捕获完成后立即导回 `about:blank` 释放 PDF viewer 内存，并每 20–30 篇周期性重建隐藏 target。
- **ScienceDirect 侧边栏链接过滤**：页面 DOM 中的 `/pdfft` 链接会混入侧边栏推荐文章的其他 PII，构造与拦截 PDF 响应时必须严格匹配当前文章自身的 `/pii/<PII>/pdfft`。
- **宿主机开启 Clash TUN 时的物理直连转发器**：在宿主机开启 `utun` Fake-IP（`198.18.0.0/15`）下，启动仅监听 `127.0.0.1:<port>`、出站通过物理网卡 `en0`（`IP_BOUND_IF` + DHCP DNS）透传字节流的本地转发器（[`scripts/direct_nic_forwarder.py`](../scripts/direct_nic_forwarder.py)），再为调试 Chrome 传入：
  ```bash
  --proxy-server=http://127.0.0.1:18080 --proxy-bypass-list="localhost,127.0.0.1,[::1]"
  ```
  既保留浏览器原生 TLS 指纹，又确保出站走真实机构出口 IP 且零篡改宿主全局网络。
