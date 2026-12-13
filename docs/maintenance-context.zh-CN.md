# 项目维护上下文手册

这份文档用于帮助维护者在更换电脑、切换账号、长时间中断后，快速恢复项目上下文。

本文档以当前仓库代码为准，优先级高于旧 README、历史口头约定和外部截图。凡是涉及触发方式、配置变量、表格结构、定时策略、消息样式、数据口径的变动，都必须同步更新本文件。

## 1. 项目当前到底在做什么

这个仓库当前维护的是一套“Roblox 数据 -> GitHub Actions -> 飞书”的自动化链路，而不是一个单独的脚本。

当前有 3 条在线运行链路，另有 `top100_message` 已下线（入口已移除，代码保留）：

| 运行模式 | 入口 | 数据来源 | 结果 |
| --- | --- | --- | --- |
| `top100_message`（已下线） | 仅本地运行；飞书 `/roblox-top100` 与 GitHub Actions 下拉选项已移除 | Roblox 榜单接口 | 输出 JSON/CSV |
| `top_trending_sheet` | 飞书 `/roblox-top-day`（定时已并入每日早报） | Roblox 榜单接口 | 发送 `今日关注` 卡片，更新历史排名，并输出 JSON |
| `roblox_project_daily_metrics` | 飞书 `/roblox-project-metrics`（定时已并入每日早报） | Roblox Creator Analytics 接口 | 更新每个项目自己的飞书表，并发送表格链接 |
| `roblox_money` | test 群 `/roblox-money`（定时已并入每日早报） | Roblox Creator Analytics 收入指标 | 发送第一、第三至第七项目的收入卡片日报，并输出 JSON/CSV |
| `daily_brief` | 飞书 `/roblox-brief`、Cloudflare Cron `10 1 * * *` | 榜单接口 + Creator Analytics | 同步项目表格，全量群与精简群各发一张每日早报卡片，并输出 JSON |
| `ccu_sample` | Cloudflare Cron `10 7 * * *`、`10 13 * * *`、`10 19 * * *` | Roblox 游戏详情接口 | 为下一次早报积累 CCU 采样，写入数据分支；不发飞书消息 |

如果有人还把它理解成“抓一下 Top100 然后发群”，那已经是过时认知。

## 2. 端到端架构

当前系统分 5 层：

1. Cloudflare Worker
   - 文件：[`worker/src/index.js`](../worker/src/index.js)
   - 负责接收飞书事件回调
   - 负责接收 Cloudflare Cron Trigger
   - 负责事件去重
   - 负责调用 GitHub Actions `workflow_dispatch`

2. GitHub Actions
   - 文件：[`/.github/workflows/roblox_rank_sync.yml`](../.github/workflows/roblox_rank_sync.yml)
   - 负责统一注入运行环境变量
   - 负责执行 `python -m app.main`
   - 负责上传 artifacts
   - 仓库曾有一个 push 到 `main` 后调用 OpenAI 的 AI 代码审核工作流（`ai_code_review.yml`）。因一直未配置 `OPENAI_API_KEY`、每次运行都失败，2026-10-27 停用，2026-11-11 连同脚本、测试和说明文档一并删除；需要时可从删除前的提交恢复

3. Python 主程序
   - 文件：[`app/main.py`](../app/main.py)
   - 负责按 `RUN_REPORT_MODE` 分流
   - 负责抓 Roblox 数据
   - 负责写本地产物
   - 负责更新飞书表格与发送飞书消息

4. 飞书
   - 作为命令触发入口
   - 作为表格和消息展示端
   - 通过应用身份调用消息 API 与电子表格 API

5. GitHub Variables
   - 作为跨次运行的轻量持久化存储
   - 保存飞书表格 token、sheet id、Top Trending 历史排名

### 2.1 两种触发源

当前只有两种官方触发源：

1. 飞书群命令
   - Worker 收到事件
   - 校验来源
   - dispatch GitHub Actions
   - 先回一条“已提交任务”
   - 运行结束后 Python 回发最终结果

2. Cloudflare Cron
   - Worker 直接按 cron 分流到不同 `report_mode`
   - 不使用 GitHub Actions 自带 `schedule`
   - Top Trending 与项目日报统一发到 `SCHEDULE_CHAT_IDS`
   - 收入日报只发到 `ROBLOX_MONEY_TEST_CHAT_IDS`

## 3. 四条运行模式的真实行为

### 3.1 `top100_message`（已下线，代码保留）

2026-10-27 起该模式下线：Worker 不再响应 `/roblox-top100`，GitHub Actions 的 `report_mode` 下拉选项不再包含该模式；Python 侧抓取、输出代码保留，便于以后恢复。

恢复方法：

1. 在 [`worker/src/index.js`](../worker/src/index.js) 的 `resolveCommand()` 中加回 `/roblox-top100` -> `top100_message` 映射，并重新部署 Worker
2. 在 [`/.github/workflows/roblox_rank_sync.yml`](../.github/workflows/roblox_rank_sync.yml) 的 `report_mode` 选项中加回 `top100_message`

当前入口：

- 仅本地运行（`RUN_REPORT_MODE` 未设置时默认就是该模式）

执行路径：

1. `app/main.py` 调用 `RobloxClient.fetch_top_games()`
2. `RobloxClient` 根据 `ROBLOX_SORT_ID` 决定榜单，默认 `top-playing-now`
3. 拉取榜单、游戏详情、本地化名称、缩略图
4. 写入 `data/top100_YYYY-MM-DD.json` 和 `data/top100_YYYY-MM-DD.csv`
5. 成功时不再发送飞书摘要消息，只保留本地产物更新；失败通知仍走飞书失败消息

配置要点：

- `ROBLOX_SORT_ID` 当前只对这个模式生效
- `ROBLOX_CREATOR_COOKIE` 在这个模式下不是强制必需，但建议配置，否则容易漏掉登录态可见内容
- 成功通知已关闭，`RUN_CHAT_ID` / `FEISHU_BOT_WEBHOOK` 只影响失败通知兜底

输出特点：

- 只写本地 JSON/CSV，不写飞书表格
- 成功文案不再发送；失败文案仍由 [`app/summary.py`](../app/summary.py) 生成

### 3.2 `top_trending_sheet`

入口：

- 飞书命令 `/roblox-top-day`
- 自 2026-10-27 起不再单独定时；定时的榜单抓取与正式历史排名维护由 `daily_brief` 完成

执行路径：

1. `app/main.py` 固定抓 4 个榜单：
   - `top-trending`（热门榜）
   - `up-and-coming`（新秀榜）
   - `top-playing-now`
   - `top-earning`
2. 跳过缩略图请求，因为当前不再写飞书表格
3. 先按旧 GitHub Variables 计算最近 7 天历史上榜集合
4. 更新历史排名到 GitHub Variables
5. 发送 `今日关注` 飞书卡片
6. 只输出本地 JSON artifact，不再生成 CSV

这个模式的关键维护事实：

- 当前主流程没有使用 `ROBLOX_TOP_TRENDING_SORT_ID`
- 即使工作流里注入了 `ROBLOX_TOP_TRENDING_SORT_ID`，也不会改变这里实际抓取的 sort id
- 真正决定 sort id 的是 [`app/main.py`](../app/main.py) 里的硬编码分流
- `RobloxClient.fetch_games_by_sort_id` 只请求传入的 sortId，失败直接报错，已移除跨 sortId 回退（项目规则见 [`AGENTS.md`](../AGENTS.md)“数据真实性”）。各榜单失败时整个行业趋势进入“数据异常”。2026-11-03 之前请求的是 `Top_Trending_V4` / `Up_And_Coming_V4`，这两个 sortId 已返回 404，旧代码会自动回退到 `top-trending`，导致新秀榜（含飞书新秀榜表与历史排名）一直是热门榜的数据
- 历史排名变量记录写入时的 sortId（`{"sort_id": ..., "history": [...]}`）。sortId 不一致的历史视为不可比；没有标记的旧新秀榜历史同样不可比（`UNTAGGED_RANK_HISTORY_STALE_SORT_IDS`）。不可比的榜单当天以自身为基线：不判断新上榜和排名变化，写入时丢弃旧历史，从第二天起恢复正常对比
- `top-earning` 会通过 `pageToken` 尽量分页抓取前 300 名；如果 Roblox Explore 接口返回不足 300 条，则按实际返回记录；如果该榜单临时失败，本次会跳过收入榜历史排名更新，不阻断其他 3 个榜单和今日关注卡片
- 这个模式不再创建、更新或发送飞书表格链接；旧表格 token、sheet id 变量仅作为历史遗留配置保留

#### 正式和测试历史排名切换规则

Top Trending 维护了“正式”和“测试”两套历史排名变量。

切换规则仍复用 [`app/top_trending_sheet.py`](../app/top_trending_sheet.py)：

- 只有 `RUN_TRIGGER_SOURCE=cloudflare_cron` 时，才使用正式历史排名变量
- 其他触发源全部走测试历史排名变量

这意味着：

- 飞书手动命令 `/roblox-top-day` 默认读写测试历史排名
- GitHub Actions 页面手动 `Run workflow` 默认也读写测试历史排名
- 只有 Cloudflare 定时任务才会读写正式历史排名

如果有人说“我手动跑了 `/roblox-top-day`，怎么正式历史排名没变”，这通常不是 bug，而是当前设计使然。

#### 当前持久化的变量

正式历史排名变量：

- `FEISHU_TOP_TRENDING_SPREADSHEET_TOKEN`
- `FEISHU_TOP_TRENDING_SHEET_ID`
- `FEISHU_UP_AND_COMING_SHEET_ID`
- `FEISHU_TOP_PLAYING_NOW_SHEET_ID`
- `FEISHU_TOP_EARNING_SHEET_ID`
- `FEISHU_TOP_TRENDING_PREV_RANKS`
- `FEISHU_UP_AND_COMING_PREV_RANKS`
- `FEISHU_TOP_PLAYING_NOW_PREV_RANKS`
- `FEISHU_TOP_EARNING_PREV_RANKS`
- `FEISHU_TOP_TRENDING_SPREADSHEET_TITLE`

测试历史排名变量：

- `FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TOKEN`
- `FEISHU_TOP_TRENDING_TEST_SHEET_ID`
- `FEISHU_UP_AND_COMING_TEST_SHEET_ID`
- `FEISHU_TOP_PLAYING_NOW_TEST_SHEET_ID`
- `FEISHU_TOP_EARNING_TEST_SHEET_ID`
- `FEISHU_TOP_TRENDING_TEST_PREV_RANKS`
- `FEISHU_UP_AND_COMING_TEST_PREV_RANKS`
- `FEISHU_TOP_PLAYING_NOW_TEST_PREV_RANKS`
- `FEISHU_TOP_EARNING_TEST_PREV_RANKS`
- `FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TITLE`

其中 spreadsheet token、sheet id、spreadsheet title 变量是旧飞书表格链路遗留配置；当前 Top Trending 主链路只读写 `*_PREV_RANKS` 历史排名变量。

#### 今日关注规则

`今日关注` 卡片由 [`app/top_trending_briefing.py`](../app/top_trending_briefing.py) 构建，当前规则是：

- 首次上线日期只取接口返回的 `created`；缺失时视为上线时间未知（不算新游、表格显示 `-`），不用更新时间或抓取时间代替，避免老游戏被当成新游
- 只关注“最近 7 天未进入同一个榜单，且首次上线未满 180 天（约 6 个月）”的游戏；这里的“未上榜”按榜单维度分别判断，不是跨 4 个榜单全局排除
- 聚合 4 个榜单后按游戏去重
- 优先显示排名更高的记录
- 最多显示 10 条
- 游戏名优先显示“英文名 + 中文名”
- 每个游戏的上榜来源单独另起一行展示，格式为 `新进榜单 | 当天其他命中榜单`
- 不同榜单标签使用不同颜色；其中 `收入榜` 最醒目且优先展示，`新秀榜` 次之，`热门榜` 使用绿色，`在玩榜` 使用灰色
- 示例：某游戏昨天首次进入新游/新秀榜，今天又首次进入 Top Earning，只要它此前 7 天没有进入过 Top Earning，今天仍会出现在 `今日关注` 中，并显示 `收入榜 #排名`

#### 历史表格代码状态

[`app/top_trending_sheet.py`](../app/top_trending_sheet.py) 仍保留旧飞书多 Sheet 的表格构建、样式和历史排名工具函数，当前主流程只复用其中的变量解析与历史排名读写能力。

Top Trending 主流程不再调用旧表格同步函数，不再写缩略图、列宽、行高、字体颜色、高亮或排名变化到飞书表格。

#### 产物注意点

这个模式只把 `top_trending_v4` 这一份榜单写成本地 JSON：

- `data/top_trending_YYYY-MM-DD.json`

如果未来需要把 4 个榜单都落盘，目前要改 [`app/main.py`](../app/main.py) 和 [`app/storage.py`](../app/storage.py)。

### 3.3 `roblox_project_daily_metrics`

入口：

- 飞书命令 `/roblox-project-metrics`
- 自 2026-10-27 起不再单独定时；每天的表格同步由 `daily_brief` 定时任务完成

执行路径：

1. `app/main.py` 调用 `resolve_project_metrics_variables()`
2. 根据 `ROBLOX_CREATOR_OVERVIEW_URL`、`ROBLOX_CREATOR_OVERVIEW_URL_3` 至 `ROBLOX_CREATOR_OVERVIEW_URL_7` 解析需要抓取的项目
3. 逐个项目调用 `RobloxCreatorMetricsClient.fetch_project_daily_metrics()`
4. 按项目写各自的飞书表格
5. 将所有成功项目的数据合并写入本地 JSON/CSV
6. 对部分失败项目发送补充失败说明

2026-10-27 起，第二槽位 Jail Ur Fiends（`9707829514`）和第六槽位 TNT（`10767359040`）已从代码中删除，不再抓取、写表或推送；原 `ROBLOX_PROJECT_METRICS_DISABLE_SECOND_PROJECT` 开关一并移除。两者的飞书表格保留为历史归档，不再更新。槽位编号保持 1、3、4、5 不变，避免改动已保存表格 token 的 GitHub Variables 名称。

2026-12-12 起新增第六槽位 Throw friend（`10767359040`）和第七槽位 Cook zombies（`10770631902`），所有群可见，并计入收入。Cook zombies 起始日为 2026-12-04；Throw friend 起始日为 2026-12-05，原因见下方“数据窗口与日期口径”中的项目起始日列表。`10767359040` 与原 TNT 是同一个 Universe ID；旧 TNT 表的 `FEISHU_PROJECT_METRICS_6_*` Variables 此前已删除，因此第六槽位首次运行会新建 Throw friend 表格，不写入旧 TNT 表。

第一项目 `Shoot Or Shot` 的项目日报表格仍会更新并写入 artifacts，但表格链接只发送到 test 群。Worker 会把 `ROBLOX_MONEY_TEST_CHAT_IDS` 作为 `project_metrics_primary_project_test_chat_ids` 传给 GitHub Actions，Python 侧只向 `RUN_CHAT_ID` 与这组 test 群的交集发送第一项目链接。如果不是通过 Worker 触发，可用 GitHub Variable `PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS` 作为兜底。

`Soccer RNG`（`10304101434`）和 `soccer大亨版`（`10403337696`）的项目日报链接及抓取失败明细也只发到上述 test 群名单中的本次目标群，即全量群；精简群不接收上述两个项目的日报信息。规则按项目 ID 判断，不依赖群名、项目显示名称或配置槽位。其他启用项目的链接仍发送给本次全部目标群，项目抓取、表格更新和 artifacts 仍包含这两个受限项目（Soccer RNG、soccer大亨版）。

项目日报失败摘要按接收群生成：全量群保留完整明细，精简群移除两个受限项目（Soccer RNG、soccer大亨版）的失败明细并重新计算失败项目数；过滤后没有失败项则不发摘要。处理包含受限项目的结果时，若全量群名单或 `RUN_CHAT_ID` 为空，会在表格同步与结果发送前报错；需要向全量群发送但缺少飞书应用凭据时同样报错，不回退到全群或固定 webhook。

#### 当前项目日报能力边界

当前支持 6 个项目，代码里提供六套配置槽位（编号 1、3、4、5、6、7）：

- `ROBLOX_CREATOR_OVERVIEW_URL`
- `ROBLOX_CREATOR_OVERVIEW_URL_3`
- `ROBLOX_CREATOR_OVERVIEW_URL_4`
- `ROBLOX_CREATOR_OVERVIEW_URL_5`
- `ROBLOX_CREATOR_OVERVIEW_URL_6`
- `ROBLOX_CREATOR_OVERVIEW_URL_7`

以及对应六套飞书表变量：

- `FEISHU_PROJECT_METRICS_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_SHEET_ID`
- `FEISHU_PROJECT_METRICS_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_3_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_3_SHEET_ID`
- `FEISHU_PROJECT_METRICS_3_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_4_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_4_SHEET_ID`
- `FEISHU_PROJECT_METRICS_4_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_5_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_5_SHEET_ID`
- `FEISHU_PROJECT_METRICS_5_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_6_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_6_SHEET_ID`
- `FEISHU_PROJECT_METRICS_6_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_7_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_7_SHEET_ID`
- `FEISHU_PROJECT_METRICS_7_SPREADSHEET_TITLE`

如果要新增项目，必须同步修改：

- [`app/config.py`](../app/config.py)
- [`app/project_metrics_sheet.py`](../app/project_metrics_sheet.py)
- [`/.github/workflows/roblox_rank_sync.yml`](../.github/workflows/roblox_rank_sync.yml)
- 相关测试

#### 数据窗口与日期口径

项目日报的可查日期范围由 [`app/roblox_creator_metrics_client.py`](../app/roblox_creator_metrics_client.py) 决定，实际查询日期由 [`app/project_metrics_sheet.py`](../app/project_metrics_sheet.py) 根据旧表内容生成：

- 以业务时区午夜为界
- 默认范围是“项目起始日到昨天”
- 整体日期范围不会因为 `PeakConcurrentPlayers` 的 28 天保留期而截断，仍按项目起始日到昨天生成候选日期
- 实际查询按空单元格字段生成计划：已有日期行只回查仍为空的指标，已有非空单元格不会被新结果覆盖
- 如果某个历史日期只缺 `peak_ccu`，但该日期已超出 Roblox 当前可查保留期，本次会跳过该字段，避免重复请求已明确不可查的历史 PeakConcurrentPlayers
- 若没有已保存的飞书表目标，则按项目起始日到昨天补齐当前表格容量内的日期

当前项目起始日定义在 [`app/project_metrics_models.py`](../app/project_metrics_models.py)：

- `9682356542`：`2026-03-09`
- `10170801715`：`2026-05-31`
- `10304101434`：`2026-06-18`
- `10403337696`：`2026-07-06`
- `10767359040`：`2026-12-05`。原定 12-04，但 2026-12-13 首次运行时 Roblox `PeakConcurrentPlayers` 对该项目只返回 12-05 起的数据（同一查询范围下 Cook zombies 返回 12-03 起），12-04 缺核心字段 `peak_ccu` 导致整个项目进入失败摘要、未建表，因此从 12-05 开始；12-04 的其他指标不进表
- `10770631902`：`2026-12-04`

#### 当前指标来源

项目日报的核心字段以 Roblox Creator Dashboard Explore 页面每日粒度为准，不使用 Overview 顶部卡片或 7 日平均口径：

- `AveragePlayTimeMinutesPerDAU` -> `平均在线时长` 和 `平均在线时长同类排名`
- `ForwardD1Retention` -> `次留` 和 `次留同类排名`
- `ForwardD7Retention` -> `7留` 和 `7留同类排名`
- `PayingUsersCVR` -> `付费率` 和 `付费率同类排名`
- `AverageRevenuePerPayingUser` -> `付费用户平均收入` 和 `付费用户平均收入同类排名`
- `RFYQualifiedPTR` -> `QPTR`
- `RFYPlayThroughRate` -> `PTR`
- `RFYDeepEngagementRate` -> `DPTR`

这些字段的数值通过 Roblox Analytics Query Gateway 读取 Daily 序列。`付费用户平均收入` 按 Roblox Daily 指标原始数值写入，不自动加美元符号。

同类排名列的实际来源是 `benchmark-scorecard` 接口（按同名 Daily 指标请求，不使用 `L7Average...` 指标），只写排名列，不覆盖 Daily 数值列：

- 依据（2026-11-03 用线上调试快照核对）：Daily datapoint 不返回任何 percentile 字段；scorecard 的 `currentValue` 与同一 `metricTime` 的 Daily 数值完全一致；`Troll ur friends` 的推荐基准百分位 18th 与 Creator Dashboard 页面默认显示一致。代码仍保留从 Daily datapoint 读取 percentile 的逻辑，接口日后返回时优先使用。
- 只读取 `recommendedType` 对应 benchmark 的 `currentPercentile`。不同项目的推荐基准可能不同（例如 `Troll ur friends` 为相似体验，其余项目为品类），这与 Dashboard 页面一致。缺少推荐基准时留空，不改用其他基准。
- scorecard 每次只返回最新一个 `metricTime`，漏跑的日期之后无法补回排名，保持留空。
- 同一天的 Daily 数值已取到、但与 scorecard `currentValue` 格式化后不一致时，该排名留空，并在调试快照 `direct_query_attempts` 中记录 `rank_skipped`；缺少日期或推荐基准时记录 `rank_missing`。

当前代码内临时开启了 `PROJECT_METRICS_FORCE_DAILY_CORE_REFRESH = True`，用于修正飞书表格中已经写入的旧口径核心字段。该开关只强制回查并覆盖上述 Daily 核心字段，不影响 `PeakConcurrentPlayers`、`ARPDAU`、五分钟留存、Home Recommendation、性能和崩溃类字段的“只补空”日常逻辑。表格历史数据修正完成后，应将该常量改回 `False` 并提交，恢复日常增量更新。

项目日报的其他补充字段主要直接走 Roblox Analytics Query Gateway：

- `PeakConcurrentPlayers`
- `AverageRevenuePerUser`
- `AveragePlayTimeMinutesPerDAU`
- `ForwardD1Retention`
- `ForwardD7Retention`
- `PayingUsersCVR`
- `AverageRevenuePerPayingUser`
- `RFYQualifiedPTR`
- `RFYPlayThroughRate`
- `RFYDeepEngagementRate`
- `TotalSessionsEndedInBucket`
- `UniqueUsersWithImpressions`
- `DailyActiveUsers`（`IsNewUser=New`，按 `AcquisitionSource` 拆分）
- `ClientCrashRate15m`
- `ClientMemoryUsageAvg`
- `ClientFpsAvg`
- `ServerCrashCount`
- `MemoryUsageAvg`（Creator Dashboard URL 中展示为 `ServerMemoryUsageV2`，前端会映射到该 API 指标）
- `ServerFrameRateAvg`

同时还会查询：

- `feature-permissions`
- `status-config`
- `metrics/metadata`

`metrics/metadata` 的作用很重要：

- 用于判断指标最新可用日期
- 用于过滤还未成熟的留存和 cohort 数据
- 避免把“未来还没产出”的空数据错误写进日报

收入日报是例外：Creator Analytics 的收入 metadata 可能落后于 Explore 页面实际返回的收入序列，
因此 `roblox_money` 不使用 metadata 的日期截断收入查询，而是以实际收入序列返回的最大业务日期为准。

`Home Recommendation数量` 与新增用户来源列是两个不同口径：

- `Home Recommendation数量` 继续使用 `UniqueUsersWithImpressions`，表示 Home Recommendation 曝光用户数。
- `推荐新增` 使用 `DailyActiveUsers`，筛选 `IsNewUser=New` 后取 `AcquisitionSource=Home Recommendation` 的每日人数。
- `广告新增` 使用同一次 `DailyActiveUsers` 查询，取 `AcquisitionSource=Sponsored Ads` 的每日人数。
- 接口明确返回 `0` 时写入 `0`；接口未返回对应日期或来源时留空，不把缺失数据伪装成零。
- 两个新增用户来源字段参与已有的按日期、按字段历史回填，适用于所有启用的项目日报。

客户端设备内存使用 `ClientMemoryUsageAvg`，沿用 `Platform` breakdown 分别读取 `Tablet`、`Computer` 和 `Phone`。接口原始值按字节处理，同一业务日有多个点时先取日平均，再按 `1024^3 bytes = 1 GB` 换算，最多保留两位小数并去掉末尾多余零。飞书中的 `平板内存`、`PC内存`、`手机内存` 均显示为 GB；旧表中的百分比和明显超过 `1024 GB` 的旧版错误换算值属于已废弃口径，读取时会视为空值并进入字段级历史回填，不能回填实际值的日期保持空白。

`移动端帧率` 继续使用 `ClientFpsAvg` 的 Daily 指标和 Universe 查询范围，只增加 `Platform` breakdown 并提取 `Phone` 序列；不增加 `Place` 筛选。同一业务日有多个 Phone 数据点时取平均并显示为 FPS。旧表中的 `客户端帧率` 是未区分平台的旧口径，迁移时不再沿用其数值，而是把对应日期的 `client_frame_rate` 字段置空并进入历史回填；内部字段名及 JSON/CSV 键名仍保持 `client_frame_rate`。

#### 项目日报表格表现层规则

项目日报表包含 `ARPDAU` 列，数据来源为 Roblox Creator Analytics 的 `AverageRevenuePerUser` 日粒度指标。该列位于 `付费率` 前方，按货币格式写入，不参与同类排名字体颜色或加粗样式。

`Home Recommendation数量` 后依次为 `推荐新增`、`广告新增`。既有飞书表首次迁移时会在该位置真实插入两列，使原有后续列的数据、字体和单元格格式整体右移；迁移逻辑会识别已经插入但尚未重写表头的中间状态，避免失败重试时重复插列。当前表格最后一列为 `AC`，读写范围由表头数量自动推导，避免以后新增列时再次漏读后部字段。

项目日报的同类排名列会按单元格内容中的数值部分设置字体颜色：

- `>= 90` 固定为深绿色
- `>= 50` 到 `< 90` 在浅绿色到深绿色之间渐变
- `>= 25` 到 `< 50` 在黄色到浅绿色之间渐变
- `>= 0` 到 `< 25` 在红色到黄色之间渐变

写表后会先把当前排名列和旧版排名列字体重置为黑色，并清理旧版排名列粗体残留，再把当前排名列数据区设置为加粗，最后对有有效数值的当前排名单元格应用渐变色，避免新增列后旧排名样式残留到普通指标列。

#### 部分成功是允许的

项目日报模式允许“有的项目成功，有的项目失败”。

当前行为：

- 抓取阶段不因单个项目、单个日期或单个指标失败而中断
- 成功项目照常写表并回发链接
- 失败项目单独追加一条“项目日报抓取异常”通知
- 如果所有项目都失败，也会生成空 artifact 并发送失败摘要，不再让 GitHub Actions 因抓取失败变红
- 这个模式同样依赖飞书应用身份调用电子表格 API，只有 webhook 无法完成写表

#### 核心字段与调试快照

项目日报默认把 `peak_ccu` 视为核心字段：

- `9682356542` 等未特殊配置的项目，如果某个待写入日期缺少 `peak_ccu`，该项目本次会进入失败摘要，不会把缺峰值 PCU 的日报行静默写入表格。
- 若某项目在 Roblox analytics 接口中长期缺失 `PeakConcurrentPlayers`，可在 `app/project_metrics_models.py` 的 `PROJECT_REQUIRED_FIELDS` 中为该项目放宽核心字段；当前启用的项目都按默认规则校验。
- 非核心指标缺失时仍会留空，并写出调试快照用于排查。

当项目日报缺少任意指标时，会在 `OUTPUT_DIR` 下按项目写出：

- `data/creator_overview_debug_<project_id>.json`

这个文件包含：

- 已抓到的指标
- 缺失字段列表
- 每次 direct query 的请求与响应摘录
- HTML/可见文本/脚本字段占位

当前项目日报主链路主要依赖 direct query，因此排查时优先看 `direct_query_attempts`，不要默认认为 HTML 片段一定有用。非核心指标缺失只会留空并写调试快照；核心字段缺失会让对应项目进入失败摘要，避免继续写入关键指标不完整的日期行。

#### Cookie 失效（HTTP 401）

普通接口错误会被各查询点记录到调试快照后按空数据处理，但 HTTP 401 例外：

- Creator Analytics 任一请求返回 `401`（Roblox 返回 `code 9002 "User is not authenticated"`）时，`RobloxCreatorMetricsClient` 抛出 `RobloxCreatorAuthenticationError`，当前项目立即中止，不再继续请求其余指标，也不写 `creator_overview_debug_<project_id>.json`。
- `app/main.py` 记住该异常后，项目日报中后续仍需抓取的项目、以及收入日报中后续所有项目都不再向 Roblox 发请求，直接以同一原因进入失败明细；项目日报中表格已完整、无需抓取的项目仍照常同步表格并发送链接。
- 失败原因统一为 `Roblox 登录 Cookie 已失效（HTTP 401），请更新 GitHub Secret ROBLOX_CREATOR_COOKIE`，失败通知的格式和分群路由不变。
- `403` 不视为 Cookie 失效：它可能是 CSRF token 需要刷新（客户端会自动刷新重试），也可能是账号没有该项目的权限。

### 3.4 `roblox_money`

入口：

- test 群命令 `/roblox-money`
- 自 2026-10-27 起不再单独定时；每天的收入由 `daily_brief` 只发给全量群

执行路径：

1. Worker 校验命令来源群必须在 `ROBLOX_MONEY_TEST_CHAT_IDS`
2. `app/main.py` 调用收入日报项目解析逻辑，默认按顺序使用第一项目，以及第三槽位 `Troll ur friends`（`10170801715`）、第四槽位 `Soccer RNG`（`10304101434`）、第五槽位 `soccer大亨版`（`10403337696`）、第六槽位 `Throw friend`（`10767359040`）和第七槽位 `Cook zombies`（`10770631902`）的 overview URL；未配置的项目槽位会自动跳过
3. `RobloxCreatorMetricsClient.fetch_project_revenue_series()` 查询 Creator Analytics 总收入候选指标
4. Python 侧按配置 `ROBLOX_MONEY_USD_PER_100K_ROBUX` 将 Robux 换算成美元
5. 发送收入日报飞书卡片，不创建或更新飞书表格
6. 输出 `data/roblox_money_YYYY-MM-DD.json/csv`

#### 收入口径

- 每日收入展示 Roblox Analytics 当前最新可用收入日期的一天收入，避免早上抓到尚未产出的日期
- 收入查询以实际收入序列返回的最大业务日期为准，不使用可能滞后的 `metrics/metadata` 日期硬截断
- 月累计按统计日所在自然月计算，从自然月 1 日累计到该统计日
- 2026 年 5 月因为功能起始日是 `2026-05-01`，所以本月累计从 `2026-05-01` 开始
- 后续月份自动从当月 1 日开始累计
- 不使用 `AverageRevenuePerPayingUser` / ARPPU 推算总收入
- 当前候选总收入指标顺序为 `Revenue`、`TotalRevenue`、`DailyRevenue`

#### test 群限制

- 手动命令只允许 `ROBLOX_MONEY_TEST_CHAT_IDS` 里的群触发
- 每日早报中的收入部分同样只发给该名单内的全量群

### 3.5 `daily_brief`（每日早报）

入口：

- 飞书命令 `/roblox-brief`
- Cloudflare Cron `10 1 * * *`（北京时间 09:10），2026-10-27 起取代原来 09:00 / 09:10 / 09:20 三个定时任务

执行路径：

1. 抓取阶段依次抓榜单（与 `top_trending_sheet` 相同的四个榜单）、项目指标（与项目日报相同）、收入（与收入日报相同）；任一部分失败只记录原因，不影响其余部分
2. 行业趋势：
   - 大盘涨跌：卡片只写一行，结论在前，例如 `大盘平稳｜在玩榜前 100 合计 457 万（较昨天 -1%，较上周同日 +3%）`。结论看较上周同日（同一个星期几相比，抵消周末效应）：超过 +10% 为上涨、低于 −10% 为下滑，其余平稳；缺少上周同日数据时写“大盘暂不判断”，不改用其他日期。头部前 10 的合计仍写入历史，但卡片不再展示（容易被一两款超大游戏带着走）
   - 值得关注项目：把创建不超过 90 天、CCU ≥3,000 的新游分成“新面孔”和“增长快”两栏，各选一款“今日最突出”；另有长线潜力、头部新游趋势两个小栏。规则见下文“值得关注项目规则”
   - 品类风向：只看新游（与值得关注项目同一范围），回答“新游在哪些品类上做起来了”
     - 新面孔明显集中时才写，即同一品类 ≥3 款且占当天新面孔 ≥30%，例如“今日新面孔 14 款中 5 款是 Tycoon”
     - 新游各品类的款数占比（某品类款数 ÷ 当天新游总款数，未标品类的游戏计入分母），与自身历史比较：先看较昨天，占比变化 ≥5 个百分点的品类最多列 2 个，例如“新游款数占比较昨天变化：Tycoon 12% → 18%（+6 个百分点，现 28 款）”；昨天没有明显变化再看较上周同日；都没有时写“新游格局稳定”和占比前 3，每个附上历史占比作参照（有上周同日用上周同日，否则用昨天），例如“Tycoon 28 款 18%（上周同日 16%）”；完全没有历史时照样列前 3，句末写“历史数据积累中，暂不判断多少”，不拿其他数据当参照
     - 2026-11-12 起由热门榜全部游戏改为只看新游：热门榜会被老牌大作进出带偏，2026-11-11 Action RPG 占比 19% → 5%，完全是 Blox Fruits（25.4 万在线）掉出热门榜，并非玩家离开这个品类
     - 2026-11-12 同日又由按 CCU 改为按款数，并去掉“主要是某款游戏带来的”：按 CCU 算会被单款游戏的在线涨跌左右，且原来没有明显变化时只写“Tycoon 24%”这样的单个占比，看不出多还是少。同日试过拿热门榜里上线超过 90 天的老游戏作参照，但当天热门榜前 100 里老游戏只有 18 款、合计 25 万在线，一款 Forsaken 就占了 1 vs All 的 33%，放弃
3. 自家项目：先把指标写入各项目飞书表格，再从写入后的整表计算统计日核心数字，并与前 7 天均值比较（有效天数不足 4 天不判断）
4. 收入：日收入同样与前 7 天均值比较
5. 按群发送：全量群收到全部项目、收入和全部故障明细；精简群只看到 Troll ur friends、Throw friend、Cook zombies 等非受限项目，不含收入，故障明细跟随数据可见性
6. 输出 `data/daily_brief_YYYY-MM-DD.json`（原始抓取结果）、`data/daily_brief_spotlight_YYYY-MM-DD.json`（值得关注项目各栏全部命中的游戏及每条证据，含卡片上没展示的，便于核对漏报和调门槛）与 `data/daily_brief_cards_YYYY-MM-DD.json`（各群实际卡片，先落盘再发送）

#### 值得关注项目规则

2026-11-11 重写，取代原来的“爆发分”总分制。起因：总分里收入榜信号最多占 11 分、入选线 10～12 分，在线暴涨本身不加分。13 Days to Escape 11-08 两天内在线涨到 3 倍没有入选，直到 11-11 爬上收入榜才出现；Barber Simulator 11-11 首次上榜只有 4 分、排第 98。

- 范围：四个榜单（热门、新秀、在玩前 100，收入榜前 300）里创建不超过 90 天、CCU ≥3,000 的游戏。更老的游戏和上线时间未知的游戏不参与（2026-11-11 曾单列“老游戏收入异动”，同日按使用者意见删除）
- 卡片只展示两栏排名靠前的游戏，栏目标题写“共 N 款，展示前 M 款”；其余游戏不在卡片上列出（2026-11-11 曾在栏末列一行“其余 N 款”，名单太长、难读，同日删除），完整名单只在明细产物里，且照常计入命中历史
- **新面孔**：最近 14 天（不含当天）没在上述范围内出现过，依据数据分支上的游戏每日快照判断；只在收入榜 100 名以后首次出现的也算。按 CCU 从高到低，卡片展示前 6 款（含今日最突出）
- **增长快**：不是新面孔，且以下三类证据任一成立。先按证据条数、再按较昨天比大盘多涨的幅度排序，卡片展示前 8 款（含今日最突出）
  - 在线：较昨天比大盘多涨 ≥50%，或较 3 天前比大盘多涨 ≥100%。“比大盘多涨” = 游戏涨幅 ÷ 在玩榜前 100 合计 CCU 的同期涨幅 − 1。必须扣除大盘：直接用日环比，周六会有二十多款命中、周一一款都没有
  - 晋榜：最近 7 次运行首次进入热门榜或在玩榜前 100
  - 收入：最近 7 次运行首次进入收入榜前 300、较上次上升 ≥20 名，或从 100 名以外冲进前 100。卡片只在进了收入榜考察范围时写收入榜位置，没写即没进；不估算收入。收入证据已写了较上次的变化时，收入榜位置后面不再重复
- 一款游戏第一天出现在新面孔，之后有增长证据才会出现在增长快；连续多天在增长快里标注“连续第 N 天增长”
- 条目写法：新面孔每款一行（名字｜品类｜CCU｜上线天数｜出现的榜单）；增长快第一行是名字和品类、CCU、上线天数，第二行是增长证据、连续增长天数和收入榜位置。CCU 采样足够时写日均，否则写当次；不再写近似峰值、三个榜单的名次和上榜天数（2026-11-12 精简，信息重复或不参与判断）
- **今日最突出**：新面孔里 CCU 最高的一款、增长快里排第一的一款，各放一个灰底面板，没有最低门槛
- **长线潜力**：判定为“留得住”、且没有在新面孔或增长快卡片上展示的新游，按单局时长从长到短至多 3 款；增长快里排名靠后、卡片没展示的也可以出现在这里。两栏条目只在“留不住”时附一行留存结论，提醒昙花一现；今日最突出总是写出留存结论（快照不足时写“留存数据积累中”）。判定规则见下文“长线潜力规则”
- **头部新游趋势**：回答“最大的几款新游现在是在涨还是在掉”。排名稳定的头部新游没有变化事件，两栏都不会命中（2026-11-04 热门榜第 1 的 DONT SPLASH 就没有进早报），所以单列
  - 选取：固定取在玩榜排名最高的 3 款新游，不和其他栏去重，名单才不会因为某天进了增长快而时有时无
  - 每行只写结论和解释它的在线人数，例如 `▲ 上升｜在线 7.7 万 → 19.5 万（较上周同日 +153%）`。两个数字都取每天早报那一次抓取的值；变化超过 +10% 为上升、低于 −10% 为回落，其余平稳
  - 上周同日有快照但没有这款游戏：说明它一周前不在各榜前列，写 `✨ 新晋｜在线 N（一周前未上榜）`，不算百分比
  - 上周同日整天没有快照：写“缺少上周同日数据，今天不判断”并进入“数据异常”，不改用其他日期
  - 2026-11-12 按使用者意见改版：原来每行有在玩榜名次与变化、较昨天和较上周的在线变化、连续在榜天数、品类、日均与峰值 CCU、上线天数、收入榜变化共十余项，重点被淹没，且较昨天 −54%、状态却是“上升”这类数字互相矛盾
- 命中历史：定时任务把每天进入新面孔、增长快的游戏写入数据分支的 `spotlight_hit_history.json`，保留 14 天，同一天只保留第一次写入；只用于“连续第 N 天增长”。读取失败时当天不标注并进入“数据异常”，且不写入
- 缺数据的处理（不回退、不充数）：
  - 游戏每日快照读取失败：不判断新面孔、在线涨幅和长线潜力，进入“数据异常”；晋榜、收入证据照常
  - 回看窗口内没有任何快照：不判断新面孔和在线涨幅，不会把所有游戏都当成新面孔
  - 缺少恰好昨天（或 3 天前）的游戏或大盘快照：当天不判断对应的在线涨幅，不用相邻日期代替
  - 快照历史不足 14 天时按实际天数回看，卡片标题写明“近 N 天没上过榜”
  - 某个榜单没有排名历史：不判断该榜的晋榜和收入证据，不会把整张榜都当成新进榜
- “一周前”的名次取正式/测试排名历史中保存的最早一次运行（保留 7 次，每天一次定时任务时约等于 7 天）
- 手动运行读的是测试排名历史，它只在手动运行时更新，所以晋榜和收入证据的对比对象可能是很多天前；手动运行适合看卡片样式，内容以定时任务为准。2026-11-11 22:36 的手动运行就因此把 112 款游戏算进了增长快，其中 58 款唯一的证据是“新进某榜”，同期定时数据重放只有 22～41 款
- 手动运行早于当天的定时早报（例如凌晨运行，当天 09:10 的快照还没存下）时，此刻抓到的在线、访问与各天 09:10 的快照不是同一时刻，相减也不足一天，所以留存结论和头部新游趋势都不判断，卡片写“手动运行早于今天的定时早报，以定时早报为准”。起因：2026-11-12 01:06 的手动运行把昨天 09:10 到当时约 16 小时的新增访问当成一整天，+1 Gun Forge 的单局时长被算成 55 分钟（按实际时长折算约 36 分钟）。当天定时早报之后的手动运行会直接用当天存下的快照，不受影响。增长快的“比大盘多涨”与大盘涨跌仍照常计算：游戏和大盘取的是同一时刻，偏差大部分抵消，但不完全准确
- 所有门槛与展示条数都在 [`app/daily_brief_rules.py`](../app/daily_brief_rules.py) 的“值得关注项目”段；分栏与证据判定在 [`app/market_spotlight.py`](../app/market_spotlight.py)，命中历史在 [`app/spotlight_hit_history.py`](../app/spotlight_hit_history.py)

#### 长线潜力规则

- 数据来源：早报每天抓到的榜单记录本身带有 CCU、累计访问、点赞、点踩。定时任务把各榜单前 100 名（收入榜前 300 名）中上线不超过 180 天的游戏按天存一份快照（约 190 款，每天约 11KB），保留 15 天（新面孔要回看当天之前的 14 天）；“较峰值”仍只看含当天在内的 14 天
- 目的：回答“这款游戏能不能留住玩家”，只看留存与口碑，不含变现（变现已在增长快的收入榜证据里体现）
- 结论分三档，卡片写“结论｜关键数据”，例如 `● 留得住｜单局约 33 分钟 · 在线守住 14 日峰值的 100%`：
  - ○ **留不住**：估算单局 <8 分钟，或当前在线不到 14 日峰值的 40%，或好评率 <75%，任一项即是
  - ● **留得住**：估算单局 ≥20 分钟，且当前在线 ≥14 日峰值的 80%
  - ◐ **待观察**：其余情况
- 好评率可以用奖励引导玩家去点，所以高好评不加分，只在低于 75% 时判留不住，并在卡片上写“好评仅 N%”；好评率正常时不写
- 单局时长算不出（采样不足）或疑似挂机时不能判留得住，但守住峰值或好评偏低时仍判留不住
- 2026-11-12 按使用者意见改版，取代原来的长线分：原来一行有长线总分和在线较前 3 日、较峰值、连续在榜、估算时长、好评、好评走势、收入榜一周走势等 6～7 条依据，分数需要先知道门槛才看得懂；连续在榜天数受快照起始日限制不准；收入榜走势属于变现，混在留存里。按 2026-11-09～11-11 真实数据，每天约 4～10 款留得住
- 存储位置：仓库数据分支 `data-history` 上的 `game_trend_history.json`（可用环境变量 `GAME_TREND_HISTORY_BRANCH` / `GAME_TREND_HISTORY_PATH` 覆盖）。体积超出单个 GitHub Variable 的 48KB 上限，且现有 Variables 总量已较大，所以不放 Variables
  - 读写使用 `GH_TOKEN`（fine-grained token `roblox-top100-vars`），需要 **Contents: Read and write** 权限；2026-10-30 已添加
  - 只有定时任务写入，手动运行只读；同一天只保留第一次写入的快照，与大盘历史口径一致
  - 读取失败时当天不写入，避免用只有当天的数据覆盖历史；写入失败只记日志（提示检查 Contents 权限和分支是否存在），早报照常发送
  - 该分支只放数据文件，不含代码
- 至少有 3 天快照（含当天）才判断留存；不足时不判断，长线潜力栏显示“数据积累中（已记录 N 天，还需 M 天）”
- 估算单局时长 = 全天平均 CCU × 1440 ÷ 日均新增访问，是用公开的在线人数和累计访问量估算的，不是 Roblox 后台数据，所以卡片写“约”。超过 120 分钟视为挂机类，不参与判断。全天平均 CCU 来自一天多次采样，规则见下文“CCU 采样规则”；采样不足时写“单局时长暂无（采样不足）”，不用单次 CCU 代替
  - 长线潜力栏有游戏时，标题后用灰色小字写出估算方法：“单局时长为估算：全天平均在线 × 24 小时 ÷ 每天新增访问；平均在线取一天 4 次采样，超过 120 分钟视为挂机”，数字取规则常量；栏内没有游戏时不写
  - 2026-11-12 与 RoMonitor 公开的估算单局时长（同样原理）对照 6 款游戏，相差都在 5% 以内，例如 Throw Food For Animals 18.3 / 17.9 分钟、DONT SPLASH 7.6 / 7.5 分钟
  - 固定偏差：挂机类偏高；频繁换服、重进的游戏偏低（每重进一次多算一次访问）
- “较峰值”和大盘涨跌比较每天同一时刻（09:10）的 CCU：同一时刻对比，时段影响基本抵消
- 好评率优先用相邻两天新增投票计算（新增投票不足 50 票时退回累计好评率）
- 所有门槛与展示条数都在 [`app/daily_brief_rules.py`](../app/daily_brief_rules.py) 的“长线潜力”段；指标计算在 [`app/game_trend_history.py`](../app/game_trend_history.py)，判定在 [`app/market_spotlight.py`](../app/market_spotlight.py) 的 `_judge_retention`

#### CCU 采样规则（`ccu_sample`）

- 原因：09:10（北京时间）是 UTC 01:10，正好是美国晚上。2026-11-04 与 Rotrends 对照，ATV/UTV Carolina Leaners 当时 CCU 10,694、7 天均值 5,066，估算时长 44 分钟、Rotrends 22 分钟；THA BRONX 3 为 32 分钟、18 分钟。这种偏差方向固定，连续采样多天也抵消不掉，只能在一天内的不同时段采样
- 触发：Cloudflare Cron UTC 07:10、13:10、19:10，加上早报自身抓到的 CCU，每个窗口共 4 次。采样不发飞书消息，失败只让本次 Actions 运行失败，由下一次早报在“数据异常”里说明
- 窗口：从上一次定时早报开始，到本次定时早报结束，与相邻两次快照的新增访问是同一区间。定时早报汇总上一窗口后，用当天快照里的游戏开启下一窗口
- 上线节奏：第一次定时早报只开启窗口（当天时长显示“样本不足”，不算数据异常），经过 3 次采样后，下一次早报才开始使用新口径
- 计算：均值 = 全部采样的平均值，近似峰值 = 采样中的最大值（通常低于真实峰值）。卡片在采样足够时显示“日均 CCU｜近似峰值”，否则显示“当次 CCU”
- 缺数据的处理（不回退、不充数）：
  - 单款游戏总采样不足 3 次：不算均值，时长显示“时长样本不足”且不计分
  - 总采样不足 4 次：进入“数据异常”（少于 3 次写“时长暂不计分”，3 次写“时长可能有偏差”）
  - 窗口不是昨天开启的：进入“数据异常”，当天不使用这些采样（例如前一天的早报没跑）
  - 接口未返回某款游戏的 `playing`：这次不计入该游戏，不按 0 处理
- 写入规则：只有定时任务写入；手动运行 `ccu_sample` 只把结果输出到 artifact（`data/ccu_sample_YYYY-MM-DD.json`），手动运行早报只读。距上次采样不足 1 小时时跳过，避免重复触发时同一时段被算两次；定时早报当天重跑不会重置已开启的窗口
- 阈值在 [`app/daily_brief_rules.py`](../app/daily_brief_rules.py) 的 `CCU_SAMPLE_*`，窗口逻辑在 [`app/game_ccu_samples.py`](../app/game_ccu_samples.py)

#### 卡片样式

卡片由 [`app/daily_brief_card.py`](../app/daily_brief_card.py) 组装，全量群与精简群共用同一套样式（飞书卡片 v1 结构），颜色、字号与标记都是该文件顶部的常量：

- 标题栏：正常为蓝色；本群可见的数据异常非空时为橙色
- 段落标题带图标并放大字号：📈 行业趋势 / 🎮 自家项目 / 💰 收入 / ⚠️ 数据异常
- 大盘为一行，结论加粗（上涨红、下滑绿、平稳不上色），后面是合计在线与涨跌
- 两个“今日最突出”各放一个灰底面板，“今日最突出 · 新面孔：”这类栏目说明为灰色；值得关注的游戏名蓝色加粗，是每行唯一加粗的彩色文字，品类、CCU、上线天数为灰色
- 栏目标题保留表情（🔥 今日最突出、🆕 新面孔、📈 增长快、🌱 长线潜力、👑 头部新游趋势），每栏只出现一次，起分段作用
- 条目里不用彩色表情（飞书 1.0 卡片 markdown 不能单独缩小表情，表情和文字一样大，会盖过游戏名），只用浅色文字和普通符号，不加粗，数字直接写在文字里：
  - 新面孔（`orange-400`）；增长证据：在线涨幅（`red-400`）、晋榜（`orange-400`）、收入榜上升（`purple-400`，避免与蓝色游戏名混淆）
  - 留存结论：● 留得住（`green-400`）、◐ 待观察（灰）、○ 留不住（`red-400`）
  - 头部新游趋势：▲ 上升（`red-400`）、– 平稳（灰）、▼ 回落（`green-400`）、＋ 新晋（`orange-400`）
- 2026-11-11 使用者反馈彩色加粗的标识比游戏名还抢眼，改为不加粗、浅一档的色阶。色阶写法来自飞书卡片“颜色枚举值”文档，该文档没写明 1.0 卡片 markdown 的 `<font color>` 是否支持；若实测不生效（文字变黑或颜色不变），把 [`app/daily_brief_card.py`](../app/daily_brief_card.py) 顶部的颜色常量改回 `orange`、`red` 等默认色即可
- 入选游戏名后附 Rotrends 详情页链接（`/game/<universe_id>`），方便点开看在线曲线。只放链接，不抓取也不展示它的数据：其使用条款禁止未经书面同意用机器人或采集工具获取数据（2026-11-04 核对，未发现公开 API 文档）
- 自家项目中有提醒的排在前面，并按方向标记 🔴 全部上涨 / 🟢 全部下跌 / 🟠 涨跌都有；无提醒的项目标 ⚪，核心数字为灰色
- 自家项目、收入的统计日期写在栏目标题里（如“🎮 自家项目（2026-11-10）”“💰 收入（截至 2026-11-10）”），只有个别项目日期不同时才在那一行单独写；核心数字没出数的写“待出”（如 D1 要第二天才算得出），不悄悄省略
- 收入当日美元金额加粗，Robux 为灰色
- 时间与触发方式放在底部灰色备注（`note` 组件）；触发方式写“定时”“手动（飞书命令）”“手动（GitHub Actions）”或“手动”，不显示触发人的用户 ID。项目日报、收入日报等其他消息仍沿用原来的写法
- 字号（`text_size`）与分栏在旧版飞书客户端上可能退化为正常字号或纵向排列，不影响内容

#### 规则与人工标记

- 所有阈值、权重、展示条数都在 [`app/daily_brief_rules.py`](../app/daily_brief_rules.py)
- 默认“宽松”档位：指标涨到 2 倍或跌到一半才提醒，崩溃率只看上涨
- 体量门槛 `PROJECT_ALERT_MIN_PEAK_CCU`（当前 100）：统计日峰值 PCU 与前 7 天峰值 PCU 均值都低于门槛的项目，指标和收入都不提醒涨跌，只列核心数字；冲上或跌破门槛的变化仍会提醒；对所有档位生效
- 项目达到一定体量后，在 `PROJECT_ALERT_PROFILE_BY_PROJECT_ID` 中把该项目 ID 标记为 `STANDARD_ALERT_PROFILE`，阈值改为 ±20%（崩溃率 +50%）

#### 历史数据口径

- 大盘 CCU 历史存在 GitHub Variable `MARKET_CCU_HISTORY`，只由定时任务写入，同一天只保留第一次写入的快照，保留 30 天；手动运行只读不写。每天的快照附带新游各品类款数（`new_game_genre_counts`，全部品类都存，只有一款的也保留）与新游总款数（`new_game_count`，占比的分母），约 0.8KB/天、30 天约 25KB，低于 Variable 48KB 上限。旧字段口径不同，读取时忽略、下次写入时自然被去掉：2026-11-12 存过新游品类 CCU 占比（`new_game_genre_permille`），2026-11-03～11-11 存的是热门榜全部游戏的品类 CCU 占比（`trending_genre_permille`）
  - 2026-11-12 用 11-05～11-12 定时早报 artifact 里的原始榜单（`daily_brief_YYYY-MM-DD.json`）按款数口径补算了这几天的 `new_game_genre_counts` / `new_game_count`，只补这两个字段，其余字段不动
- 游戏每日快照存在数据分支 `data-history` 的 `game_trend_history.json`，写入规则同上，保留 15 天；新面孔、在线涨幅和长线潜力都依赖它
- 值得关注项目的命中历史存在同一分支的 `spotlight_hit_history.json`，写入规则同上，保留 14 天
- CCU 采样的当前窗口存在同一分支的 `game_ccu_samples.json`，只保留当前窗口；汇总后的均值、近似峰值和采样次数写入当天快照
- 早报与 `top_trending_sheet` 共用排名历史：定时任务读写正式历史，手动运行读写测试历史
- 晋榜与收入榜上升与同一套历史里的最近 7 次运行、上一次运行比较；正式历史只由定时任务写入，手动补跑不会改变定时任务的比较对象，但定时任务当天被重跑时，第二次会与第一次比较

## 4. 触发映射

### 4.1 飞书命令到运行模式

默认命令映射在 [`worker/src/index.js`](../worker/src/index.js)：

| 飞书命令 | 运行模式 |
| --- | --- |
| `/roblox-top-day` | `top_trending_sheet` |
| `/roblox-project-metrics` | `roblox_project_daily_metrics` |
| `/roblox-money` | `roblox_money` |
| `/roblox-brief` | `daily_brief` |

当前是严格全字匹配，不支持模糊匹配。`/roblox-top100` 已下线，Worker 收到后按 `command_mismatch` 忽略。

Worker 允许通过环境变量改命令文本：

- `TOP_DAY_COMMAND_TEXT`
- `PROJECT_METRICS_COMMAND_TEXT`
- `ROBLOX_MONEY_COMMAND_TEXT`
- `DAILY_BRIEF_COMMAND_TEXT`

### 4.2 Cloudflare Cron 到运行模式

当前 cron 定义在 [`worker/wrangler.toml`](../worker/wrangler.toml)：

| Cron | 北京时间 | 运行模式 |
| --- | --- | --- |
| `10 1 * * *` | `09:10` | `daily_brief` |
| `10 7 * * *` | `15:10` | `ccu_sample` |
| `10 13 * * *` | `21:10` | `ccu_sample` |
| `10 19 * * *` | 次日 `03:10` | `ccu_sample` |

定时 dispatch 逻辑在 [`worker/src/index.js`](../worker/src/index.js)。旧的 `0 1 * * *`、`20 1 * * *` 已从 `wrangler.toml` 移除，Worker 收到时按未知 cron 忽略。

注意：

- 早报发送到 `SCHEDULE_CHAT_IDS`，支持逗号分隔多个 `chat_id`，原样传入 `RUN_CHAT_ID`
- `ccu_sample` 不发群，不依赖 `SCHEDULE_CHAT_IDS`，`RUN_CHAT_ID` 为空
- Worker 同时把 `ROBLOX_MONEY_TEST_CHAT_IDS` 作为全量群名单传入 `project_metrics_primary_project_test_chat_ids`；Python 把 `RUN_CHAT_ID` 中属于该名单的群视为全量群，其余为精简群
- 全量群名单为空时，所有群都按精简群处理，收入和受限项目不会发出
- 手动 `/roblox-money` 仍只允许 `ROBLOX_MONEY_TEST_CHAT_IDS` 里的群触发

### 4.3 全量群、精简群与单群修改范围

维护沟通中统一使用以下称呼，实际发送与修改以飞书 `chat_id` 唯一定位，群名仅作为辅助说明：

| 维护称呼 | 含义 | 实际飞书群名 | `chat_id` |
| --- | --- | --- | --- |
| 全量群 | 接收较完整的推送，包括受限的第一项目日报链接和收入日报 | 待核对线上配置 | 待核对线上配置 |
| 精简群 | 不接收收入日报、Shoot Or Shot 日报链接，以及两个受限项目（Soccer RNG、soccer大亨版）的日报链接和失败明细 | 待核对线上配置 | 待核对线上配置 |

截至 2026-09-25，使用者已确认“精简群”就是原先不接收收入日报、也不接收 Shoot Or Shot 日报链接的群，分流复用现有 test 群名单。尚未核对线上真实群名与 `chat_id`，核对后应补齐上表；不能把示例 ID 当成真实 ID。

代码目前没有名为“全量群 / 精简群”的独立配置或完整订阅模型，而是通过以下规则分流：

| 消息类型 | 当前接收范围 | 实现位置 |
| --- | --- | --- |
| 每日早报卡片 | 定时发到 `SCHEDULE_CHAT_IDS`，全量群收到完整版、其余群收到精简版；`/roblox-brief` 回到来源群并按同一规则判断 | `worker/src/index.js`、`app/daily_brief_audience.py` |
| 今日关注卡片 | 仅飞书命令 `/roblox-top-day` 触发，回到来源群 | `worker/src/index.js`、`app/main.py` |
| 第一项目 Shoot Or Shot 日报链接 | 限制名单非空时，只发到 `RUN_CHAT_ID` 与 `PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS` 的交集 | `app/main.py` 的 `_send_primary_project_metrics_url()` |
| 两个受限项目（Soccer RNG、soccer大亨版）的日报链接和失败明细 | 只发到 `RUN_CHAT_ID` 与 `PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS` 的交集；名单缺失时报错 | `app/main.py` 的 `_resolve_full_group_notification_config()`、`_notify_success()` |
| 其余启用项目的日报链接 | 本次 `RUN_CHAT_ID` 中的所有目标群 | `app/main.py` 的 `_notify_success()` |
| 收入日报 | 该名单非空时，飞书命令 `/roblox-money` 仅允许 `ROBLOX_MONEY_TEST_CHAT_IDS` 内的群触发并接收结果 | `worker/src/index.js` |

Worker 触发项目日报时，会把 `ROBLOX_MONEY_TEST_CHAT_IDS` 传入工作流的 `project_metrics_primary_project_test_chat_ids`，作为第一项目链接及两个受限项目（Soccer RNG、soccer大亨版）日报消息的限制名单；该输入为空时，工作流尝试使用 GitHub Variable `PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS`。变量名为兼容现有 Worker 和工作流而保留，实际用途已不限于第一项目。

这里的 test 群名单与 Top Trending 的“正式 / 测试历史排名变量”是两个独立概念：历史排名变量按 `RUN_TRIGGER_SOURCE` 选择，不按群名或群角色选择。

#### 只修改一个群时

需求必须明确“目标群（已确认对应关系的群角色或真实 `chat_id`）、消息类型、具体变化”，例如：

> 只改精简群（通过已确认的群角色或真实 `chat_id` 定位）：隐藏 Soccer RNG 和 soccer大亨版的日报链接及失败明细；全量群保持现状。

| 修改内容 | 当前影响范围与处理要求 |
| --- | --- |
| 接收哪些消息或项目链接 | 可以按目标 `chat_id` 调整发送规则；现有配置没有覆盖的单群规则需要补充实现 |
| 卡片文案、样式或展示字段 | 当前共用消息生成逻辑，直接修改公共模板会影响使用它的所有群；单群差异需要按群生成内容并分别投递 |
| 日报表格的列或数据 | 表格按项目共用，修改同一张表会影响所有可访问该表的人；如需按群展示不同表格内容，需要独立表格或其他明确的隔离方案 |
| 项目抓取或全局开关 | 影响整个运行链路；例如删除或停用某个项目会对所有群生效，不是某一个群的隐藏开关 |

当前“隐藏”表示过滤后续项目日报消息，不会删除已发送消息或修改飞书表格的访问权限。第一项目和两个受限项目（Soccer RNG、soccer大亨版）的表格仍会更新并写入 artifacts；两个受限项目（Soccer RNG、soccer大亨版）的失败明细按群过滤，其他项目的失败明细仍发送给本次全部目标群。

#### 配置边界

- 第一项目限制名单最终为空时，`_send_primary_project_metrics_url()` 会恢复向本次全部目标群发送链接，不会默认隐藏。
- 两个受限项目（Soccer RNG、soccer大亨版）的日报采用严格名单校验：名单或本次目标群为空时报错；向全量群投递必须具备飞书应用凭据，并禁用固定 webhook 回退。配置错误时本次项目日报在结果发送前停止，不能依赖第一项目的旧回退行为发送受限项目信息。
- `ROBLOX_MONEY_TEST_CHAT_IDS` 为空时，每日早报不会把任何群视为全量群；手动命令的名单校验使用 `isAllowedValue()`，空名单默认放行，仍受 `ALLOWED_CHAT_IDS` / `ALLOWED_OPEN_IDS` 限制。上文“仅 test 群可触发”的描述以该名单非空为前提。
- Python 收入日报发送逻辑直接使用 `RUN_CHAT_ID`，不会再次校验 Worker 的 test 群名单；从 GitHub Actions 直接运行时必须明确核对接收群。
- 按 `chat_id` 精确投递依赖可用的飞书应用身份。缺少应用凭据时，发送函数可能改用已配置的固定 `FEISHU_BOT_WEBHOOK`，此路径不能按 `RUN_CHAT_ID` 区分群。

修改前先核对群映射及相关线上配置，再判断影响的是发送范围、消息生成还是共享表格；验证单群变更时，应同时检查另一个群的接收规则和内容是否保持预期。

## 5. 配置到底放在哪里

### 5.1 GitHub Actions Secrets

当前 GitHub Actions 需要的核心 Secrets：

- `ROBLOX_CREATOR_COOKIE`
- `FEISHU_APP_ID`
- `FEISHU_APP_SECRET`
- `FEISHU_BOT_WEBHOOK`
- `GH_TOKEN`

说明：

- `GH_TOKEN` 在工作流里会映射成 Python 侧的 `GITHUB_VARIABLES_TOKEN`
- 它的职责不是 dispatch workflow，而是给 Python 更新 GitHub Variables，以及读写数据分支 `data-history` 上的长线潜力快照文件
- 当前对应 fine-grained token `roblox-top100-vars`，只授权本仓库，权限为 Metadata 只读、Variables 读写、Contents 读写；更换 token 时三项缺一不可

### 5.2 GitHub Actions Variables

### Top Trending 相关

当前 Top Trending 主链路只使用历史排名变量；spreadsheet token、sheet id、spreadsheet title 是旧表格链路遗留变量。

- `FEISHU_TOP_TRENDING_SPREADSHEET_TOKEN`
- `FEISHU_TOP_TRENDING_SHEET_ID`
- `FEISHU_UP_AND_COMING_SHEET_ID`
- `FEISHU_TOP_PLAYING_NOW_SHEET_ID`
- `FEISHU_TOP_EARNING_SHEET_ID`
- `FEISHU_TOP_TRENDING_PREV_RANKS`
- `FEISHU_UP_AND_COMING_PREV_RANKS`
- `FEISHU_TOP_PLAYING_NOW_PREV_RANKS`
- `FEISHU_TOP_EARNING_PREV_RANKS`
- `FEISHU_TOP_TRENDING_SPREADSHEET_TITLE`
- `FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TOKEN`
- `FEISHU_TOP_TRENDING_TEST_SHEET_ID`
- `FEISHU_UP_AND_COMING_TEST_SHEET_ID`
- `FEISHU_TOP_PLAYING_NOW_TEST_SHEET_ID`
- `FEISHU_TOP_EARNING_TEST_SHEET_ID`
- `FEISHU_TOP_TRENDING_TEST_PREV_RANKS`
- `FEISHU_UP_AND_COMING_TEST_PREV_RANKS`
- `FEISHU_TOP_PLAYING_NOW_TEST_PREV_RANKS`
- `FEISHU_TOP_EARNING_TEST_PREV_RANKS`
- `FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TITLE`

### 每日早报相关

- `MARKET_CCU_HISTORY`：大盘 CCU 每日快照历史，由早报定时任务自动创建和维护，无需手动配置

### 项目日报相关

- `ROBLOX_CREATOR_OVERVIEW_URL`
- `ROBLOX_CREATOR_OVERVIEW_URL_3`
- `ROBLOX_CREATOR_OVERVIEW_URL_4`
- `ROBLOX_CREATOR_OVERVIEW_URL_5`
- `ROBLOX_CREATOR_OVERVIEW_URL_6`
- `ROBLOX_CREATOR_OVERVIEW_URL_7`
- `PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS`；Worker 触发时通常由 `ROBLOX_MONEY_TEST_CHAT_IDS` 自动传入，用于限制第一项目表格链接及两个受限项目（Soccer RNG、soccer大亨版）日报消息只发 test 群。包含受限项目的日报结果要求该名单非空；直接从 GitHub Actions 运行时需配置该 Variable 或同名用途的工作流输入
- `FEISHU_PROJECT_METRICS_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_SHEET_ID`
- `FEISHU_PROJECT_METRICS_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_3_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_3_SHEET_ID`
- `FEISHU_PROJECT_METRICS_3_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_4_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_4_SHEET_ID`
- `FEISHU_PROJECT_METRICS_4_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_5_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_5_SHEET_ID`
- `FEISHU_PROJECT_METRICS_5_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_6_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_6_SHEET_ID`
- `FEISHU_PROJECT_METRICS_6_SPREADSHEET_TITLE`
- `FEISHU_PROJECT_METRICS_7_SPREADSHEET_TOKEN`
- `FEISHU_PROJECT_METRICS_7_SHEET_ID`
- `FEISHU_PROJECT_METRICS_7_SPREADSHEET_TITLE`

当前 GitHub Actions 会在 `ROBLOX_CREATOR_OVERVIEW_URL_3` 未配置时默认注入 `Troll ur friends` 的 overview URL：`https://create.roblox.com/dashboard/creations/experiences/10170801715/overview`。
当前 GitHub Actions 会在 `ROBLOX_CREATOR_OVERVIEW_URL_4` 未配置时默认注入 `Soccer RNG` 的 overview URL：`https://create.roblox.com/dashboard/creations/experiences/10304101434/overview`。
当前 GitHub Actions 会在 `ROBLOX_CREATOR_OVERVIEW_URL_5` 未配置时默认注入 `soccer大亨版` 的 overview URL：`https://create.roblox.com/dashboard/creations/experiences/10403337696/overview`。
当前 GitHub Actions 会在 `ROBLOX_CREATOR_OVERVIEW_URL_6` 未配置时默认注入 `Throw friend` 的 overview URL：`https://create.roblox.com/dashboard/creations/experiences/10767359040/overview`。
当前 GitHub Actions 会在 `ROBLOX_CREATOR_OVERVIEW_URL_7` 未配置时默认注入 `Cook zombies` 的 overview URL：`https://create.roblox.com/dashboard/creations/experiences/10770631902/overview`。

### 收入日报相关

- `ROBLOX_MONEY_START_DATE`，默认 `2026-05-01`
- `ROBLOX_MONEY_USD_PER_100K_ROBUX`，必填，用于 Robux 到美元换算

### 5.3 Cloudflare Worker Secrets / 环境变量

Worker 当前必需配置：

- `GH_TOKEN`
- `GH_OWNER`
- `GH_REPO`
- `GH_WORKFLOW_FILE`
- `GH_REF`
- `FEISHU_APP_ID`
- `FEISHU_APP_SECRET`
- `FEISHU_VERIFICATION_TOKEN`

常用可选配置：

- `ALLOWED_CHAT_IDS`
- `ALLOWED_OPEN_IDS`
- `SCHEDULE_CHAT_IDS`
- `ROBLOX_MONEY_TEST_CHAT_IDS`
- `TOP_DAY_COMMAND_TEXT`
- `PROJECT_METRICS_COMMAND_TEXT`
- `ROBLOX_MONEY_COMMAND_TEXT`
- `EVENT_DEDUP_TTL_SECONDS`
- `EVENT_DEDUP_KV_BINDING`

说明：

- Worker 里的 `GH_TOKEN` 是给 Worker 调 GitHub Dispatch API 用的
- 这和 GitHub Actions 里的 `GH_TOKEN` 可以是同一个，也可以不是
- 如果 `ALLOWED_CHAT_IDS` / `ALLOWED_OPEN_IDS` 留空，则默认放行所有群或用户

### 5.4 本地运行环境变量

本地 `.env.example` 只覆盖了最基础的榜单运行参数。

如果要在本地调试完整链路，还需要自行补齐：

- 飞书应用参数
- GitHub Variables token
- 项目日报 overview URL
- 项目日报飞书表格 token / sheet id
- 收入日报汇率 `ROBLOX_MONEY_USD_PER_100K_ROBUX`

## 6. 持久化与状态管理

### 6.1 本地文件产物

写盘逻辑在 [`app/storage.py`](../app/storage.py)。

按模式分别生成：

- `top100_YYYY-MM-DD.json/csv`
- `top_trending_YYYY-MM-DD.json`
- `project_metrics_YYYY-MM-DD.json/csv`
- `roblox_money_YYYY-MM-DD.json/csv`
- `creator_overview_debug_<project_id>.json`（仅项目日报缺关键指标时）
- `daily_brief_YYYY-MM-DD.json`、`daily_brief_spotlight_YYYY-MM-DD.json`、`daily_brief_cards_YYYY-MM-DD.json`（每日早报）
- `ccu_sample_YYYY-MM-DD.json`（CCU 采样）

GitHub Actions 会上传：

- `roblox-top100-data`
- `project-metrics-data`（仅项目日报模式）

### 6.2 Top Trending 历史排名

Top Trending 历史排名保存在 GitHub Variables 中，当前结构是一个 JSON：

```json
{
  "history": [
    {
      "ranks": {
        "123": 1,
        "456": 2
      }
    }
  ]
}
```

维护要点：

- 当前只保留最近 7 次历史
- 新写入格式只保存 `ranks`，最近上榜集合由 `ranks` 的 key 推导；旧的 `place_ids` + `ranks` 格式仍兼容读取
- 单个 GitHub Actions Variable 不能超过 48KB；如果历史 payload 过大，会优先裁掉最老历史记录，避免收入榜 300 条历史写入失败
- 既用于“排名变化”计算
- 也用于“最近 7 天是否上过榜”判断

### 6.3 飞书表格目标

项目日报飞书表格 token 和 sheet id 会在首次创建后回写 GitHub Variables。

也就是说：

- 项目日报首次运行时可能会创建新表
- 后续运行默认复用旧表
- 如果删了 GitHub Variables 但没删飞书表，就会创建新的表并切换指向
- Top Trending 当前不再创建或更新飞书表格

### 6.4 长线潜力每日快照

每日早报的“长线潜力”依赖数据分支 `data-history` 上的 `game_trend_history.json`，结构为：

```json
{
  "version": 1,
  "games": {
    "<place_id>": [["2026-10-30", 86514, 91630805, 54680, 7456]]
  }
}
```

每条快照依次为日期、CCU、累计访问、累计点赞、累计点踩，按日期从新到旧；采样足够时再追加全天平均 CCU、近似峰值、采样次数（共 8 项）。该分支是孤立分支，只放数据文件；删除文件后新面孔、在线涨幅、留存结论和头部新游趋势都会暂停判断，长线潜力重新从“数据积累中”开始。

同一分支的 `game_ccu_samples.json` 保存当前采样窗口：

```json
{
  "version": 1,
  "window_date": "2026-11-05",
  "universes": {"<universe_id>": 123},
  "sampled_at": ["2026-11-05T07:10:30Z"],
  "games": {"<place_id>": [8123]}
}
```

`window_date` 是开启窗口的早报日期，`universes` 是采样名单（值为 place_id）。删除该文件后，下一次定时早报会重新开启窗口。

### 6.5 Worker 事件去重

Worker 事件去重默认使用 Cloudflare KV：

- 绑定名默认 `EVENT_DEDUP_KV`
- 默认 TTL 为 600 秒

如果 KV 没配置：

- Worker 会退回内存 `Map`
- 在冷启动或实例切换时不能可靠去重

因此新环境部署时，KV namespace 不是“锦上添花”，而是建议同步建好。

## 7. 重要代码索引

### 主流程

- [`app/main.py`](../app/main.py)
  - 主入口
  - 模式分流
  - 成功/失败通知收口

- [`app/config.py`](../app/config.py)
  - 所有运行时配置的唯一入口

### 榜单链路

- [`app/roblox_client.py`](../app/roblox_client.py)
  - Roblox 榜单抓取
  - 登录态请求头
  - 排行榜、详情、本地化聚合；Top Trending 当前跳过缩略图请求

- [`app/top_trending_sheet.py`](../app/top_trending_sheet.py)
  - Top Trending 历史表格结构
  - 正式/测试历史排名切换
  - 历史排名读写

- [`app/top_trending_briefing.py`](../app/top_trending_briefing.py)
  - `今日关注` 卡片构建

### 项目日报链路

- [`app/roblox_creator_metrics_client.py`](../app/roblox_creator_metrics_client.py)
  - Creator Analytics 指标抓取
  - direct query / metadata / debug snapshot

- [`app/project_metrics_models.py`](../app/project_metrics_models.py)
  - 项目起始日
  - 核心字段要求

- [`app/project_metrics_sheet.py`](../app/project_metrics_sheet.py)
  - 项目日报表头
  - 合并与整表重建逻辑

### 每日早报链路

- [`app/daily_brief_rules.py`](../app/daily_brief_rules.py)
  - 阈值、门槛、展示条数、项目观测档位等业务规则数据
- [`app/market_pulse.py`](../app/market_pulse.py)
  - 大盘 CCU 快照、历史维护与涨跌对比
- [`app/market_spotlight.py`](../app/market_spotlight.py)
  - 值得关注项目的分栏（新面孔、增长快等）与证据判定、留存结论、头部新游趋势、品类风向
- [`app/spotlight_hit_history.py`](../app/spotlight_hit_history.py)
  - 值得关注项目的每日命中历史，用于连续增长天数
- [`app/project_metrics_trend.py`](../app/project_metrics_trend.py)
  - 从项目表格内容计算统计日核心数字与超阈值提醒
- [`app/metric_baseline.py`](../app/metric_baseline.py)
  - 基线均值与阈值判断（项目指标、收入共用）
- [`app/daily_brief_audience.py`](../app/daily_brief_audience.py)
  - 全量群 / 精简群划分与内容裁剪
- [`app/daily_brief_card.py`](../app/daily_brief_card.py)
  - 早报飞书卡片组装

### 收入日报链路

- [`app/roblox_money_models.py`](../app/roblox_money_models.py)
  - 收入日报数据结构
  - 汇率与起始日期配置解析

- [`app/roblox_money_summary.py`](../app/roblox_money_summary.py)
  - 收入日报飞书卡片构建

### 飞书与 GitHub

- [`app/feishu_client.py`](../app/feishu_client.py)
  - 飞书消息、卡片、电子表格 API

- [`app/github_client.py`](../app/github_client.py)
  - GitHub Variables 持久化

### 部署与桥接

- [`/.github/workflows/roblox_rank_sync.yml`](../.github/workflows/roblox_rank_sync.yml)
  - 工作流入口
  - 环境变量注入
  - artifact 上传

- [`worker/src/index.js`](../worker/src/index.js)
  - 飞书命令桥接
  - 定时桥接
  - 事件去重

- [`worker/wrangler.toml`](../worker/wrangler.toml)
  - Worker 名称
  - KV 绑定
  - 当前 cron

## 8. 常见维护动作

### 8.1 轮换 Roblox Cookie

什么时候要做：

- 项目日报或收入日报的失败明细显示 `Roblox 登录 Cookie 已失效（HTTP 401）`
- 榜单里明显缺登录态内容
- GitHub Actions 日志出现 `Roblox creator analytics rejected the cookie` 或 `401`

处理步骤：

1. 重新获取有效 `.ROBLOSECURITY`
2. 更新 GitHub Secret `ROBLOX_CREATOR_COOKIE`
3. 手动跑一次工作流验证

### 8.2 新增一个项目日报项目

如果只是修改现有六个项目，改变量即可。

如果要新增项目，必须改代码：

1. 在 [`app/config.py`](../app/config.py) 增加新字段
2. 在工作流中增加对应环境变量注入
3. 在 [`app/project_metrics_sheet.py`](../app/project_metrics_sheet.py) 扩展变量解析
4. 在 [`app/project_metrics_models.py`](../app/project_metrics_models.py) 增加起始日期和必要字段策略
5. 如需计入收入，在 [`app/main.py`](../app/main.py) 的 `_resolve_roblox_money_variables()` 加入新槽位；如需只发全量群，把项目 ID 加入 `FULL_GROUP_ONLY_PROJECT_IDS`
6. 补齐测试

槽位的飞书表 token 与 sheet id 不需要手动配置：变量为空时首次运行会新建表格，并通过 `GH_TOKEN` 自动写回 GitHub Variables。

### 8.3 调整 Top Trending 正式/测试历史排名策略

当前判断规则只看：

- `cfg.run_report_mode == "top_trending_sheet"`
- `cfg.run_trigger_source == "cloudflare_cron"`

如果以后想让飞书手动命令也读写正式历史排名，修改点在 [`app/top_trending_sheet.py`](../app/top_trending_sheet.py) 的 `_should_use_formal_sheet()`。

### 8.4 增加新的飞书命令

需要同步改动：

1. [`worker/src/index.js`](../worker/src/index.js) 的 `resolveCommand()`
2. [`app/main.py`](../app/main.py) 的模式分流
3. [`app/config.py`](../app/config.py) 的配置入口
4. 工作流输入与环境变量注入
5. 文档和测试

### 8.5 更换 Cloudflare 账号或新环境部署

除了配置 secrets，还要注意：

- [`worker/wrangler.toml`](../worker/wrangler.toml) 当前写死了一个 `EVENT_DEDUP_KV` namespace id
- 新账号必须先创建自己的 KV namespace
- 然后把 `wrangler.toml` 里的 `id` 改成新值再部署

如果忘了这一步，Worker 很可能无法在新环境里正确部署或正确去重。

## 9. 常见排查路径

### 9.1 飞书里发命令没有任何反应

先按这个顺序查：

1. Worker `/health` 是否正常
2. 飞书事件订阅 URL 是否校验通过
3. Worker 是否已部署最新版本
4. `FEISHU_VERIFICATION_TOKEN` 是否一致
5. `ALLOWED_CHAT_IDS` / `ALLOWED_OPEN_IDS` 是否误填

### 9.2 飞书收到“已提交任务”，但没有最终结果

优先排查：

1. GitHub Actions 是否真的启动
2. GitHub workflow 是否跑失败
3. `RUN_CHAT_ID` 是否被正确传入
4. `FEISHU_APP_ID` / `FEISHU_APP_SECRET` 是否有效
5. 最终发送阶段是否退回了 webhook 但 webhook 又不可用

### 9.3 `/roblox-top-day` 跑了，但读写的是测试历史排名

先确认触发源。

这通常是正常行为，因为：

- 手动命令默认就是测试历史排名
- 定时才是正式历史排名

### 9.4 Top Trending 没有飞书表格链接

当前这是预期行为。Top Trending 主链路只发送 `今日关注` 卡片，不再创建、更新或发送飞书表格链接。

### 9.5 项目日报列为空

如果失败明细是 `Roblox 登录 Cookie 已失效（HTTP 401）`，直接按 8.1 轮换 Cookie，此时不会生成调试快照。其他情况按这个顺序查：

1. `project-metrics-data` artifact
2. `data/project_metrics_*.json`
3. `data/creator_overview_debug_<project_id>.json`
4. 对应项目是否被放宽了核心字段要求
5. `metrics/metadata` 是否显示该指标当天尚未成熟

### 9.6 榜单里缺游戏

优先检查：

1. `ROBLOX_CREATOR_COOKIE` 是否有效
2. [`app/roblox_client.py`](../app/roblox_client.py) 是否还在带 `Cookie`
3. Roblox 接口返回是否改了结构
4. 是否只是本地化名称请求失败，而非榜单本体失败；Top Trending 当前已经跳过缩略图请求

## 10. 每次改动后必须同步检查什么

发生下面这些变化时，必须同步更新本文件：

- 新增或删除 `report_mode`
- 飞书命令变化
- Cloudflare cron 变化
- Worker 环境变量变化
- GitHub Secrets / Variables 归属变化
- 新增或删除 GitHub Actions 工作流
- 表格列结构变化
- Top Trending 今日关注或历史排名规则变化
- 项目日报指标口径变化
- 项目数量上限变化
- 正式 / 测试历史排名切换规则变化
- artifact 结构变化

如果某次改动会影响“新同事能否只靠文档就接手”，那它就一定需要更新这份文档。
