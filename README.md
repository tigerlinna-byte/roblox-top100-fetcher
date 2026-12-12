# Roblox Top100 Fetcher

这个仓库当前不是单一的 Top100 抓取脚本，而是一套将 Roblox 榜单和项目指标同步到飞书的自动化系统。

## 当前支持的运行模式

| `RUN_REPORT_MODE` | 典型触发方式 | 主要行为 | 主要输出 |
| --- | --- | --- | --- |
| `top100_message`（已下线，代码保留） | 仅本地运行；飞书 `/roblox-top100` 与 GitHub Actions 下拉选项已移除 | 抓取 `top-playing-now` 榜单并写入本地产物；成功时不再发送飞书摘要 | `data/top100_YYYY-MM-DD.json/csv` |
| `top_trending_sheet` | 飞书 `/roblox-top-day` | 抓取 `top-trending`、`up-and-coming`、`top-playing-now`、`top-earning`，更新飞书多 Sheet 表格并发送 `今日关注` 卡片 | `data/top_trending_YYYY-MM-DD.json/csv` + 飞书卡片 + 飞书表格链接 |
| `roblox_project_daily_metrics` | 飞书 `/roblox-project-metrics` | 抓取 Roblox Creator Analytics 项目日报，更新每个项目各自的飞书表格 | `data/project_metrics_YYYY-MM-DD.json/csv` + 每个项目的飞书表格链接 |
| `roblox_money` | test 群 `/roblox-money` | 抓取两个 Roblox 项目的总收入，按配置汇率换算美元并发送卡片日报 | `data/roblox_money_YYYY-MM-DD.json/csv` + 飞书收入卡片 |
| `daily_brief` | 飞书 `/roblox-brief`、Cloudflare Cron（北京时间 09:10） | 一次运行汇总行业趋势（大盘涨跌、值得关注项目、品类风向）、自家项目结论与收入，全量群与精简群各发一张早报卡片 | `data/daily_brief_YYYY-MM-DD.json` + `data/daily_brief_cards_YYYY-MM-DD.json` + 飞书早报卡片 |
| `ccu_sample` | Cloudflare Cron（UTC 07:10、13:10、19:10） | 为下一次早报采样 CCU，写入数据分支 `data-history`；不发飞书消息，手动运行不写数据 | `data/ccu_sample_YYYY-MM-DD.json` + 数据分支 `game_ccu_samples.json` |

## 系统结构

1. 飞书群命令或 Cloudflare Cron 进入 [worker/src/index.js](./worker/src/index.js)。
2. Worker 校验来源、做事件去重，然后调用 GitHub Actions `workflow_dispatch`。
3. GitHub Actions 执行 [app/main.py](./app/main.py)。
4. Python 主程序根据 `RUN_REPORT_MODE` 分流，抓取 Roblox 数据、更新飞书、写本地产物。
5. GitHub Variables 持久化飞书表格 token、sheet id 和 Top Trending 历史排名。

## 需要先知道的几个关键事实

- `top_trending_sheet` 模式在主流程里使用的是固定 sort id，分别是 `top-trending`、`up-and-coming`、`top-playing-now`、`top-earning`，失败时不回退到其他 sortId。旧的 `Top_Trending_V4`、`Up_And_Coming_V4` 已返回 404。
- `top-earning` 会通过分页尽量抓取前 300 名；如果 Roblox Explore 接口返回不足 300 条，则按实际返回写表和判断今日关注；如果该榜单临时失败，本次会保留旧收入榜 Sheet，不阻断其他 3 个榜单和今日关注卡片。
- `ROBLOX_TOP_TRENDING_SORT_ID` 这个环境变量目前没有被主流程消费，不要把它当作 `/roblox-top-day` 的真实开关。
- `/roblox-top-day` 的手动触发默认写“测试表”，只有 `trigger_source=cloudflare_cron` 时才会写“正式表”。
- 项目日报当前支持六个项目入口：`ROBLOX_CREATOR_OVERVIEW_URL`、`ROBLOX_CREATOR_OVERVIEW_URL_3` 至 `ROBLOX_CREATOR_OVERVIEW_URL_7`，其中第 3 至 7 槽位在 GitHub Actions 中有默认项目。原第二槽位 Jail Ur Fiends 与第六槽位 TNT 已于 2026-10-27 删除；第六槽位自 2026-12-12 起改用于 Throw friend（与 TNT 同一 Universe ID，新建表格）。新增项目需要扩展代码和工作流。
- `/roblox-money` 默认按顺序发送第一项目、`Troll ur friends`（`10170801715`）、`Soccer RNG`（`10304101434`）、`soccer大亨版`（`10403337696`）、`Throw friend`（`10767359040`）和 `Cook zombies`（`10770631902`）的收入日报；手动命令只允许 `ROBLOX_MONEY_TEST_CHAT_IDS` 中的 test 群触发和接收；每天定时的收入改由每日早报只发给全量群。
- 收入日报展示 Roblox Analytics 当前最新可用收入日期的一天收入；月累计按该统计日所在自然月从 1 日累计到该统计日，2026 年 5 月从 `2026-05-01` 开始。
- 收入日报不使用 ARPPU 推算总收入；如果 Roblox 返回 Robux 总收入，必须配置 `ROBLOX_MONEY_USD_PER_100K_ROBUX` 才能换算美元。
- 每日早报的阈值、打分权重与项目观测档位统一放在 [app/daily_brief_rules.py](./app/daily_brief_rules.py)；所有项目默认只在指标翻倍或腰斩时提醒，需要细看的项目在 `PROJECT_ALERT_PROFILE_BY_PROJECT_ID` 中人工标记为标准观测。
- `ROBLOX_CREATOR_COOKIE` 对项目日报是必需项；对榜单链路虽然不是硬性必需，但没有它时容易漏掉需要登录态才能看到的游戏。

## 本地快速开始

1. 创建并激活虚拟环境。
2. 安装依赖：

```bash
python -m pip install -r requirements.txt
```

3. 复制环境变量模板：

```bash
cp .env.example .env
```

4. 根据要运行的模式补齐环境变量。
5. 执行一次主程序：

```bash
python -m app.main
```

## 运行测试

Python 测试：

```bash
python -m unittest discover -s tests
```

Worker 测试：

```bash
cd worker
node --test
```

## 部署入口

- GitHub Actions 工作流：[`/.github/workflows/roblox_rank_sync.yml`](./.github/workflows/roblox_rank_sync.yml)
- Cloudflare Worker：[`/worker`](./worker)
- 主维护手册：[`/docs/maintenance-context.zh-CN.md`](./docs/maintenance-context.zh-CN.md)
- 外部平台接入手册：[`/docs/external-platform-setup.zh-CN.md`](./docs/external-platform-setup.zh-CN.md)
- Worker 说明：[`/worker/README.md`](./worker/README.md)

## 推荐阅读顺序

1. 先读 [`docs/maintenance-context.zh-CN.md`](./docs/maintenance-context.zh-CN.md)，理解项目整体运作方式。
2. 再读 [`docs/external-platform-setup.zh-CN.md`](./docs/external-platform-setup.zh-CN.md)，按步骤接入 GitHub / Cloudflare / 飞书。
3. 最后根据需要查看 [`worker/README.md`](./worker/README.md) 和具体代码模块。
