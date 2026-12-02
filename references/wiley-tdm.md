# Wiley TDM：环境变量配置与机构订阅执行规范

## 注册和环境

统一变量名为 `WILEY_TDM_CLIENT_TOKEN`，不是 Elsevier key 或 Institutional Token。
用户在 Wiley 官方 Text and Data Mining 页面登录、接受条款，获取 Text and Data Click-Through Client Token；泄露时通过门户 revoke/refresh。
官方说明：https://onlinelibrary.wiley.com/library-info/resources/text-and-datamining

本机 token 仅存于权限 `600` 的 shell 环境文件（如 `~/.zshenv`），不写入技能、项目配置、日志或台账。
检查只输出是否存在，不用 `env`、`printenv`、`set -x` 或详细 trace 输出密钥：

```bash
zsh -c 'test -n "$WILEY_TDM_CLIENT_TOKEN" && printf "Wiley TDM token configured\n"'
```

---

## 接口与权限

- 请求接口：`GET https://api.wiley.com/onlinelibrary/tdm/v1/articles/{URL编码后的完整DOI}`
- 请求头：`Wiley-TDM-Client-Token` 从环境变量读取，`Accept: application/pdf`
- 重定向可能返回带签名 PDF URL，**严禁**记录 `Location`、cookies 或签名查询参数；密钥不得转发给非授权域名。
- 机构订阅可作为授权基础，但须满足期刊、年份、机构 TDM 许可和认可出口 IP 要求；不要用代理/IP 轮换绕过限流。

---

## 静默串行与失败治理

- **物理直连与代理隔离**：若宿主机开启 Clash TUN / 系统代理，运行 Wiley TDM 批量脚本前须清除进程代理变量并绑定物理网卡（如 macOS `en0` `IP_BOUND_IF`）直连机构出口，确保命中认可 IP 且不改宿主机全局网络。
- **严格单 worker 串行**：按冻结清单顺序后台执行，额度参考 60 请求 / 10 分钟，请求间隔 **`>= 10.2s`（含重试）**；不同时启动多个 Wiley 队列共享同一额度。
- **429 与 5xx**：`429` 按 `Retry-After` / reset 等待；暂时网络和 `5xx` 有限重试。
- **禁止因无订阅小刊连续返回 `403` 而触发全局熔断**：个别边缘刊/小刊无订阅属文章级权限边界，`403` 与 `404` 均只保存脱敏 HTTP 证据并记单篇未命中，**不得熔断跳过后续有订阅的主力大刊**；仅在连续 `401` 确认 token 本身鉴权失效时保存断点并停机。
- **TDM 失败回退**：先尝试机构 HTTP / 已有授权隐藏会话，再按授权通知并打开官方可见页面由人类完成验证；当次明确禁止前台时不打开页面，保存人工项，继续其他独立 DOI。

---

## 早期纯扫描老刊（1963–2001）补充校验

- 普通文本 PDF 必须满足文件头 `%PDF-`、非加密、`>= 2` 页、前 3 页匹配 DOI 或题名词覆盖率 `>= 0.55` 与真实 SHA-256 记录。
- **早期纯图像扫描存档防误杀**：Wiley TDM 返回的早期存档扫描件（如 1963–2001 年卷期）前 3 页可提取正文常为 0 字符，不能直接拒收。仅当满足以下全部条件时：
  1. 非加密且页数 `>= 2`；
  2. 前 3 页可提取文本 `< 120` 字符；
  3. 前 3 页包含 `>= 2` 张扫描图像；
  允许回退比对 `doc.metadata["title"]` 与台账预期 `title` 的词覆盖率 **`>= 0.55`** 作为零误报补充身份判据（`identity_method="pdf_metadata_title_scanned"`）。元数据缺失或不匹配仍一律拒绝。
