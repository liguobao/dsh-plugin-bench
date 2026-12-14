# DSH 远程访问复核数据 · 2026-12-14

配套报告：[DSH 远程访问插件复核](../../report/DSH远程访问插件复核-2026-12-14.md)。这是公开 GitHub/npm 信息的采集与文档复核，不是插件安装验收或源码安全审计。

## 文件

| 文件 | 内容 |
|---|---|
| `inventory.csv` | 全部 1,990 个检索候选，可按用途、复核深度、提交/发布日期筛选；UTF-8 BOM |
| `repositories.jsonl` | 每个候选的元数据、README 来源及 SHA、规则初筛标签；被查活动的仓库附提交与发布摘要 |
| `reviewed.jsonl` | 88 个重点复核仓库，含方案、边界及维护证据 |
| `summary.json` | 漏斗数量、抓取失败数、88 仓库的用途与公开进展分组 |
| `search-log.json` | 10 查询、35 页的命中数、返回数及 incomplete 标记 |
| `npm.json` | 43 个包名的 registry 查询；包含同名误认排除项，不能直接当作项目数 |
| `host-releases.json` | 最新官方发布的 tag、日期、链接 |
| `exclusions.json` | 32 个用途排除或另列判断；不是全部规则初筛排除项 |

## 必须一起看的字段

- `review_depth`：`README 重点章节与维护记录复核`、`用途排除复核`、`元数据与 README 规则初筛；未逐段复核`。**不能把自动初筛行当作已确认的远程插件。**
- `group`：88 个复核行使用人工整理的方案组；其余带 `预筛：` 前缀。`远程接入候选`不表示已经确认实现、可安装或安全。
- `kind`：专用组件/客户端、独立组合产品、通用产品适配分开记录；未逐段判定的行不硬贴原生标签。
- `route_keyword_mentions`：README 前部出现的路线词，只供检索，不是已实现能力表。例如“移除 WebRTC”也会命中 WebRTC；主报告以具体段落归纳为准。
- `readme_sha`：GitHub README **blob SHA**，不是 Git 提交 SHA；`readme_url` 与 `readme_path` 标明来源。
- `latest_default_commit`：默认分支顶部提交的 SHA、日期和链接；`pushed_at` 是仓库层面的推送时间，两者不相互替代。
- `recent_default_commits`：最多 8 条；不能用列表长度算近月提交总数、贡献者总数或提交频率。
- `recent_github_releases`：最多 3 个发布；无 GitHub Release 不等于无 npm/GitHub 源码分发。
- `npm`：优先按 registry 返回的 `repository.url` 对应仓库，再记录包名、dist-tag、版本与发布时刻。未返回 repository 的包仍保留在 `npm.json`，不自动归属；发布成功也不表示安装验收通过。
- `activity_signal`：默认分支最新提交、已拉取的 GitHub Release、来源匹配的 npm 发布中最新时间的辅助分组。归档优先单列。文档提交和版本重发也会触发该信号，不能当作“功能活跃”评分。
- `commits_error` / `releases_error` / `readme_error`：读取失败原样保留。404 可能是不可访问、迁移或缺文件，不能自动判定作者弃坑。

全部时间戳保留 UTC，报告转换为 Asia/Shanghai。API 是分批抓取，并非原子快照；特别活跃的项目可能在抓 README 与抓提交之间继续更新。

## 采集范围

历史来源为本仓库提交 `1430f4e` 的 `audit-dsh-plugin-20261209/repos.jsonl`，共 37,364 条；按 remote、pocket、mobile、tunnel、tailscale、cloudflar、webrtc、iroh、远程、手机、移动端、内网穿透、局域网、异地、公网等名称/描述关键词得到 1,125 个历史候选。

实时搜索：

```text
topic:dsh-plugin remote
topic:dsh-plugin mobile
topic:dsh-plugin 远程
topic:dsh-plugin tunnel
topic:dsh-plugin tailscale
topic:dsh-plugin gateway
topic:dsh-plugin pocket
topic:dsh-plugin 局域网
topic:dsh-plugin ssh
deepseek-harness remote
```

使用 GitHub 仓库搜索 API 分页（100/页），逐查询核对 total_count、returned 与 incomplete_results；每个查询均未超过 1,000 条上限。再补 README 中明确出现的配套和迁移仓库，规范化 `.git` 后缀及仓库跳转。没有宣称对当天整个 topic 完成重新普查，也没有把无关键词、未打 topic、未公开仓库纳入覆盖承诺。

原始 README 全文保留在本次本地采集缓存 `/tmp/dsh-remote-review-20261214/api-readmes/`；仓库内只保存来源、SHA 和复核归纳，不打包第三方 README 全文。临时目录可能被系统清理。

## 回查示例

下面只读取 GitHub 公开信息，需将占位符替换为清单中的值。

```sh
# 当前仓库元数据、默认分支提交、发布记录
gh api repos/OWNER/REPO
gh api 'repos/OWNER/REPO/commits?per_page=8'
gh api 'repos/OWNER/REPO/releases?per_page=3'

# 当前 README
gh api repos/OWNER/REPO/readme

# 复原采集时的 README blob（与清单中的 readme_sha 对应）
gh api repos/OWNER/REPO/git/blobs/README_SHA --jq .content | python3 -c 'import sys,base64;sys.stdout.buffer.write(base64.b64decode(sys.stdin.read()))'
```

判断口径遵循本仓库 [github-topic-audit skill](../../skills/github-topic-audit/SKILL.md)的“原始 API→README→用途校正→分发与维护证据→专题比较”流程。按用户要求，本轮不做兼容性测试；12 月 12 日宿主版本仅作为跟进观察点，不把不足 48 小时未更新视为弃坑。
