# PaperGet MCP 工作流编排与 17 工具路由参考

当面对**单篇论文、轻量清单、关键词文献检索、引文追踪或 Zotero 导出**时，可接入兼容的 `scansci-pdf` MCP 服务（提供 17 个高层工具）。若任务是**数千至数万篇规模文献总表**，则转入 [batch-funnel-and-pacing.md](batch-funnel-and-pacing.md) 三段式批量漏斗。

---

## MCP 17 工具速查表

### 1. 下载与缓存（3 个）
| 工具 | 功能 | 关键参数 |
|---|---|---|
| `scansci_pdf_download` | 单篇级联下载（OA/灰源/机构） | `identifier`、`strategy`、`markdown`、`bibtex`、`download_si` |
| `scansci_pdf_batch_download` | 小批量断点下载 | `identifiers`、`scihub_enabled`、`batch_id`、`resume` |
| `scansci_pdf_cache_clear` | 清理本地下载缓存 | `identifier`（省略则清空） |

**下载策略（`download_strategy`）**：
- `fastest`（默认）：多源竞速（受 `scihub_enabled` 控制）；
- `oa_first`：开放获取优先，失败后回退；
- `scihub_first` / `scihub_only`：仅在未声明 `legal_only` 时启用；
- `legal_only`：严格仅走合法开放获取与机构订阅通道，绝不触碰灰色源（不可被下层调度悄悄覆写）。

### 2. 检索、发现与队列准备（7 个）
| 工具 | 功能 | 关键参数 |
|---|---|---|
| `scansci_pdf_find` | 系统综述检索规划与估算 | `action=plan\|estimate\|smoke\|calibrate`、`query`、`domain` |
| `scansci_pdf_search` | OpenAlex 关键词/作者检索 | `query`、`author`、`limit`、`year_from`、`year_to`、`sort` |
| `scansci_pdf_expand_citations` | 引文向前/向后追踪 | `query`、`rounds`（≤5）、`citation_source` |
| `scansci_pdf_parse_list` | 解析 BibTeX / APA / DOI 清单 | `file_path` |
| `scansci_pdf_prepare_queue` | DOI 验证与 OA 解析（45s 预算） | `action=verify\|resolve_oa\|build\|full`、`candidates_json` |
| `scansci_pdf_citation` | 导出标准引文 | `identifier`、`format`（`bibtex` / `ris` / `endnote`） |
| `scansci_pdf_zotero_push` | 推送已校验文献到 Zotero | `identifier` |

### 3. 配置、渠道、登录与诊断（7 个）
| 工具 | 功能 | 关键参数 |
|---|---|---|
| `scansci_pdf_config` | 读取/修改脱敏配置 | `key`、`value` |
| `scansci_pdf_channel_status` | 检查机构渠道连通状态 | `kind=webvpn\|carsi\|ezproxy\|browser\|webvpn_test` |
| `scansci_pdf_schools` | 搜索/配置 WebVPN 高校节点 | `action=search\|set`、`query`、`school` |
| `scansci_pdf_login` | 统一机构可见登录入口 | `kind=publisher\|webvpn\|carsi\|ezproxy\|custom\|cookie_import` |
| `scansci_pdf_diagnostics` | 运行环境/网络/来源体检 | `check=health\|network\|sources\|setup` |
| `scansci_pdf_tor` | 独立 Tor 通道开关 | `action=install\|start\|stop`、`use_bridges` |
| `scansci_pdf_elsevier_setup` | 仅在显式重启 API 评估时使用 | `test` |

---

## 常用轻量工作流

1. **模糊主题检索 → 验证队列 → 下载**：
   `scansci_pdf_search` → `scansci_pdf_prepare_queue(action="full")` → 依据用户授权策略调用 `scansci_pdf_download` 或转机构隐藏页面链路。
2. **高校 WebVPN 校外访问**：
   `scansci_pdf_schools(action="search" / "set")` → `scansci_pdf_login(kind="webvpn")` 完成可见认证 → `scansci_pdf_channel_status(kind="webvpn_test", doi=...)` → 正常下载。
3. **大规模队列（千篇以上）**：
   不要用轻量循环逐篇调 MCP，直接走 [batch-funnel-and-pacing.md](batch-funnel-and-pacing.md) 的三段式批量漏斗 + 物理网卡直连 + `FileLock` 原子写回。
