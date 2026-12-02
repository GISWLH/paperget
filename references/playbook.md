# PaperGet 反爬、镜像健康与台账一致性作战手册（PLAYBOOK）

> **给所有开发者与 Agent**：每一条规则都对应一次真实的生产事故。修改任何下载、反爬或台账代码前，请先读完本手册。

## 核心工程铁律

1. **单一健康状态源（禁止多套缓存并存）**
   所有镜像/渠道验证墙与结构性冷却状态必须统一保存在 `domain_db` 的 `wall_state` 表（SQLite + WAL，每操作开闭连接），严禁在内存里另起平行 `dict` 或分散 JSON 状态文件。剪枝清理条件使用 `last_solve` 而非 `cooldown_until=0`。
2. **修复必须配回归测试**
   没有对应单元测试的行为修复在下一次重构中必然回退。
3. **用户数据与凭据永不进仓库**
   DOI 清单、个人 API key、cookies、带签名重定向 URL 严禁写入 Git 仓库、技能文件或错误日志。
4. **看门狗匹配必须带完整绝对路径**
   多队列并发时，用裸脚本名执行 `pgrep`/`pkill` 会误杀其他子项目的健康 worker；所有进程匹配与退休逻辑必须锚定 `<PROJECT_ROOT>/scripts/<worker>.py`，停机路径使用 `halt_exit()` 先逐一回收直接子进程再 `os._exit(code)`。
5. **严禁自动破解或绕过人机验证墙**
   对任何 Cloudflare Turnstile、Altcha、reCAPTCHA、“Are you a robot?” 或 PoW 门禁，**绝不使用脚本、OCR 或无头点击去求解或绕过**。一旦触发人机验证：
   - 灰色源/公共镜像：立即停止请求、写入冷却状态（基础 `90s × 3`，上限 `900s`；结构坏死冷却 `7200s`），或切至合规 OA / 机构通道；
   - 官方出版社订阅（如 ScienceDirect）：停机保存断点并提示用户在可见官方浏览器中手动完成验证。
6. **区分“真·库里没有”与“路由/验证墙故障”**
   只有引擎明确打开文章详情页并打出 `not_in_library*`（含带括号限定词如 `not_in_library(no pdf url)`）才记为未命中；若日志出现 `structural_homepage`、`challenge_*`、`network(...)`、`http_4xx`，说明链路根本未达文章页，必须记为 `SKIP-ROUTE` 留在待扫队列并触发熔断休息，避免把网络/验证故障记成数百条假 MISS。
7. **磁盘已校验 PDF 是覆盖率的唯一权威**
   增量回写台账在批次中途必然存在滞后。审计“已下多少 / 漏了多少”必须直接扫描 `data/raw/papers/<sha256[:20]>/paper.pdf` 磁盘实存校验文件，并反向核对清单中每个 `success=True` 是否确实在盘且零跨 DOI 碰撞（`stale-capture bleed`）。
8. **禁止从告警行自身成功判定触发误报**
   看门狗在判定 `pending_human` 前必须排除本身代表成功入库的行，防止带关键词的正常状态标签引发假熔断。
9. **不能用统计计数器为 0 推断某条 Lane 没跑**
   当某源（如 LibGen）全部未命中直接 `return None` 且竞速逻辑仅对非空返回记账时，`source_scores` 的低尝试次数不代表通道离线，核查应以逐篇网络请求日志为准。

---

## 节奏与冷却基线参数

- **验证冷却最小间隔**：`_WALL_MIN_SPACING_SEC = 25` 秒
- **撞墙退避**：`90s × 3` 指数递增，上限 `900s`（15 分钟）
- **结构性坏死域名冷却**：`_MIRROR_STRUCTURAL_COOLDOWN_SEC = 7200` 秒（2 小时）
- **MDPI 官方域名互斥冷却**：单并发串行 + `>= 10s` 冷却；3 次失败冷却 `1800s`；遇验证即当次永久禁用
- **Elsevier 隐藏页**：`Fetch.getResponseBody >= 240s`（总捕获 `>= 270s`），单篇上限 `160 MB`，超时即销毁重建 target + WS
