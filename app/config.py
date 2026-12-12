from __future__ import annotations

import os
from dataclasses import dataclass


# Cloudflare 定时任务触发时的来源标识；正式历史数据（排名、大盘 CCU）只由定时任务写入。
SCHEDULED_TRIGGER_SOURCE = "cloudflare_cron"

@dataclass(frozen=True)
class Config:
    output_dir: str = "./data"
    retry_max_attempts: int = 3
    retry_backoff_seconds: float = 2.0
    request_timeout_seconds: int = 15
    api_limit: int = 100
    roblox_sort_id: str = "top-playing-now"
    roblox_top_trending_sort_id: str = ""
    roblox_creator_overview_url: str = ""
    roblox_creator_overview_url_3: str = ""
    roblox_creator_overview_url_4: str = ""
    roblox_creator_overview_url_5: str = ""
    roblox_creator_overview_url_6: str = ""
    roblox_creator_overview_url_7: str = ""
    project_metrics_primary_project_test_chat_ids: str = ""
    roblox_creator_cookie: str = ""
    roblox_money_start_date: str = "2026-05-01"
    roblox_money_usd_per_100k_robux: str = ""
    feishu_bot_webhook: str = ""
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_timezone: str = "Asia/Shanghai"
    run_trigger_source: str = "manual"
    run_trigger_actor: str = ""
    run_chat_id: str = ""
    run_report_mode: str = "top100_message"
    github_repo_owner: str = ""
    github_repo_name: str = ""
    github_variables_token: str = ""
    feishu_top_trending_spreadsheet_token: str = ""
    feishu_top_trending_sheet_id: str = ""
    feishu_up_and_coming_sheet_id: str = ""
    feishu_top_playing_now_sheet_id: str = ""
    feishu_top_earning_sheet_id: str = ""
    feishu_top_trending_prev_ranks: str = ""
    feishu_up_and_coming_prev_ranks: str = ""
    feishu_top_playing_now_prev_ranks: str = ""
    feishu_top_earning_prev_ranks: str = ""
    # 大盘 CCU 每日快照历史（JSON），由每日早报定时任务维护。
    market_ccu_history: str = ""
    # 榜单游戏每日快照历史（长线潜力用）存放的数据分支与文件；体积超出 Variable 上限，所以放仓库文件。
    game_trend_history_branch: str = "data-history"
    game_trend_history_path: str = "game_trend_history.json"
    # 一天多次 CCU 采样的当前窗口，与快照放在同一数据分支。
    game_ccu_samples_path: str = "game_ccu_samples.json"
    feishu_top_trending_spreadsheet_title: str = "Roblox Top 100"
    feishu_top_trending_test_spreadsheet_token: str = ""
    feishu_top_trending_test_sheet_id: str = ""
    feishu_up_and_coming_test_sheet_id: str = ""
    feishu_top_playing_now_test_sheet_id: str = ""
    feishu_top_earning_test_sheet_id: str = ""
    feishu_top_trending_test_prev_ranks: str = ""
    feishu_up_and_coming_test_prev_ranks: str = ""
    feishu_top_playing_now_test_prev_ranks: str = ""
    feishu_top_earning_test_prev_ranks: str = ""
    feishu_top_trending_test_spreadsheet_title: str = "Roblox Top 100 Test"
    feishu_project_metrics_spreadsheet_token: str = ""
    feishu_project_metrics_sheet_id: str = ""
    feishu_project_metrics_spreadsheet_title: str = "Shoot Or Shot"
    feishu_project_metrics_3_spreadsheet_token: str = ""
    feishu_project_metrics_3_sheet_id: str = ""
    feishu_project_metrics_3_spreadsheet_title: str = "Troll ur friends"
    feishu_project_metrics_4_spreadsheet_token: str = ""
    feishu_project_metrics_4_sheet_id: str = ""
    feishu_project_metrics_4_spreadsheet_title: str = "Soccer RNG"
    feishu_project_metrics_5_spreadsheet_token: str = ""
    feishu_project_metrics_5_sheet_id: str = ""
    feishu_project_metrics_5_spreadsheet_title: str = "soccer大亨版"
    feishu_project_metrics_6_spreadsheet_token: str = ""
    feishu_project_metrics_6_sheet_id: str = ""
    feishu_project_metrics_6_spreadsheet_title: str = "Throw friend"
    feishu_project_metrics_7_spreadsheet_token: str = ""
    feishu_project_metrics_7_sheet_id: str = ""
    feishu_project_metrics_7_spreadsheet_title: str = "Cook zombies"



def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    return int(value)



def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if not value:
        return default
    return float(value)



def _split_repository_slug(value: str) -> tuple[str, str]:
    parts = [part for part in value.split("/", 1) if part]
    if len(parts) != 2:
        return "", ""
    return parts[0], parts[1]



def load_config() -> Config:
    repo_owner = os.getenv("GITHUB_REPOSITORY_OWNER", "")
    repo_name = os.getenv("GITHUB_REPOSITORY_NAME", "")
    if not repo_owner or not repo_name:
        fallback_owner, fallback_name = _split_repository_slug(os.getenv("GITHUB_REPOSITORY", ""))
        repo_owner = repo_owner or fallback_owner
        repo_name = repo_name or fallback_name

    return Config(
        output_dir=os.getenv("OUTPUT_DIR", "./data"),
        retry_max_attempts=max(1, _get_int("RETRY_MAX_ATTEMPTS", 3)),
        retry_backoff_seconds=max(0.1, _get_float("RETRY_BACKOFF_SECONDS", 2.0)),
        request_timeout_seconds=max(1, _get_int("REQUEST_TIMEOUT_SECONDS", 15)),
        api_limit=max(1, min(100, _get_int("API_LIMIT", 100))),
        roblox_sort_id=os.getenv("ROBLOX_SORT_ID", "top-playing-now"),
        roblox_top_trending_sort_id=os.getenv("ROBLOX_TOP_TRENDING_SORT_ID", ""),
        roblox_creator_overview_url=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL", ""),
        roblox_creator_overview_url_3=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL_3", ""),
        roblox_creator_overview_url_4=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL_4", ""),
        roblox_creator_overview_url_5=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL_5", ""),
        roblox_creator_overview_url_6=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL_6", ""),
        roblox_creator_overview_url_7=os.getenv("ROBLOX_CREATOR_OVERVIEW_URL_7", ""),
        project_metrics_primary_project_test_chat_ids=os.getenv(
            "PROJECT_METRICS_PRIMARY_PROJECT_TEST_CHAT_IDS",
            "",
        ),
        roblox_creator_cookie=os.getenv("ROBLOX_CREATOR_COOKIE", ""),
        roblox_money_start_date=os.getenv("ROBLOX_MONEY_START_DATE", "2026-05-01"),
        roblox_money_usd_per_100k_robux=os.getenv("ROBLOX_MONEY_USD_PER_100K_ROBUX", ""),
        feishu_bot_webhook=os.getenv("FEISHU_BOT_WEBHOOK", ""),
        feishu_app_id=os.getenv("FEISHU_APP_ID", ""),
        feishu_app_secret=os.getenv("FEISHU_APP_SECRET", ""),
        feishu_timezone=os.getenv("FEISHU_TIMEZONE", "Asia/Shanghai"),
        run_trigger_source=os.getenv("RUN_TRIGGER_SOURCE", "manual"),
        run_trigger_actor=os.getenv("RUN_TRIGGER_ACTOR", ""),
        run_chat_id=os.getenv("RUN_CHAT_ID", ""),
        run_report_mode=os.getenv("RUN_REPORT_MODE", "top100_message"),
        github_repo_owner=repo_owner,
        github_repo_name=repo_name,
        github_variables_token=os.getenv("GITHUB_VARIABLES_TOKEN", ""),
        feishu_top_trending_spreadsheet_token=os.getenv(
            "FEISHU_TOP_TRENDING_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_top_trending_sheet_id=os.getenv("FEISHU_TOP_TRENDING_SHEET_ID", ""),
        feishu_up_and_coming_sheet_id=os.getenv("FEISHU_UP_AND_COMING_SHEET_ID", ""),
        feishu_top_playing_now_sheet_id=os.getenv("FEISHU_TOP_PLAYING_NOW_SHEET_ID", ""),
        feishu_top_earning_sheet_id=os.getenv("FEISHU_TOP_EARNING_SHEET_ID", ""),
        feishu_top_trending_prev_ranks=os.getenv("FEISHU_TOP_TRENDING_PREV_RANKS", ""),
        feishu_up_and_coming_prev_ranks=os.getenv("FEISHU_UP_AND_COMING_PREV_RANKS", ""),
        feishu_top_playing_now_prev_ranks=os.getenv("FEISHU_TOP_PLAYING_NOW_PREV_RANKS", ""),
        feishu_top_earning_prev_ranks=os.getenv("FEISHU_TOP_EARNING_PREV_RANKS", ""),
        market_ccu_history=os.getenv("MARKET_CCU_HISTORY", ""),
        game_trend_history_branch=os.getenv("GAME_TREND_HISTORY_BRANCH", "") or "data-history",
        game_trend_history_path=os.getenv("GAME_TREND_HISTORY_PATH", "") or "game_trend_history.json",
        game_ccu_samples_path=os.getenv("GAME_CCU_SAMPLES_PATH", "") or "game_ccu_samples.json",
        feishu_top_trending_spreadsheet_title=os.getenv(
            "FEISHU_TOP_TRENDING_SPREADSHEET_TITLE",
            "Roblox Top 100",
        ),
        feishu_top_trending_test_spreadsheet_token=os.getenv(
            "FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_top_trending_test_sheet_id=os.getenv("FEISHU_TOP_TRENDING_TEST_SHEET_ID", ""),
        feishu_up_and_coming_test_sheet_id=os.getenv("FEISHU_UP_AND_COMING_TEST_SHEET_ID", ""),
        feishu_top_playing_now_test_sheet_id=os.getenv("FEISHU_TOP_PLAYING_NOW_TEST_SHEET_ID", ""),
        feishu_top_earning_test_sheet_id=os.getenv("FEISHU_TOP_EARNING_TEST_SHEET_ID", ""),
        feishu_top_trending_test_prev_ranks=os.getenv("FEISHU_TOP_TRENDING_TEST_PREV_RANKS", ""),
        feishu_up_and_coming_test_prev_ranks=os.getenv("FEISHU_UP_AND_COMING_TEST_PREV_RANKS", ""),
        feishu_top_playing_now_test_prev_ranks=os.getenv("FEISHU_TOP_PLAYING_NOW_TEST_PREV_RANKS", ""),
        feishu_top_earning_test_prev_ranks=os.getenv("FEISHU_TOP_EARNING_TEST_PREV_RANKS", ""),
        feishu_top_trending_test_spreadsheet_title=os.getenv(
            "FEISHU_TOP_TRENDING_TEST_SPREADSHEET_TITLE",
            "Roblox Top 100 Test",
        ),
        feishu_project_metrics_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_SHEET_ID", ""),
        feishu_project_metrics_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_SPREADSHEET_TITLE",
            "Shoot Or Shot",
        ),
        feishu_project_metrics_3_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_3_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_3_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_3_SHEET_ID", ""),
        feishu_project_metrics_3_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_3_SPREADSHEET_TITLE",
            "Troll ur friends",
        ),
        feishu_project_metrics_4_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_4_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_4_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_4_SHEET_ID", ""),
        feishu_project_metrics_4_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_4_SPREADSHEET_TITLE",
            "Soccer RNG",
        ),
        feishu_project_metrics_5_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_5_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_5_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_5_SHEET_ID", ""),
        feishu_project_metrics_5_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_5_SPREADSHEET_TITLE",
            "soccer大亨版",
        ),
        feishu_project_metrics_6_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_6_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_6_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_6_SHEET_ID", ""),
        feishu_project_metrics_6_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_6_SPREADSHEET_TITLE",
            "Throw friend",
        ),
        feishu_project_metrics_7_spreadsheet_token=os.getenv(
            "FEISHU_PROJECT_METRICS_7_SPREADSHEET_TOKEN",
            "",
        ),
        feishu_project_metrics_7_sheet_id=os.getenv("FEISHU_PROJECT_METRICS_7_SHEET_ID", ""),
        feishu_project_metrics_7_spreadsheet_title=os.getenv(
            "FEISHU_PROJECT_METRICS_7_SPREADSHEET_TITLE",
            "Cook zombies",
        ),
    )
