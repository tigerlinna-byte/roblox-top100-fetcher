from __future__ import annotations

import unittest
from datetime import date

from app.config import Config
from app.project_metrics_models import ProjectDailyMetricsRecord, get_project_start_date
from app.project_metrics_sheet import (
    LEGACY_PROJECT_METRICS_HEADERS,
    PRE_NEW_USER_PROJECT_METRICS_HEADERS,
    PROJECT_METRICS_HEADERS,
    build_project_metrics_query_dates,
    build_project_metrics_query_plan,
    build_project_metrics_rank_color_cells,
    build_project_metrics_rebuild_rows,
    build_project_metrics_table,
    build_project_metrics_values,
    get_project_metrics_end_column_letter,
    resolve_project_metrics_column_insert_range,
    resolve_project_metrics_variables,
)


def _column(header: str) -> int:
    return PROJECT_METRICS_HEADERS.index(header)


class ProjectMetricsSheetTests(unittest.TestCase):
    def test_resolve_project_metrics_variables_returns_each_configured_project(self) -> None:
        variables = resolve_project_metrics_variables(
            Config(
                roblox_creator_overview_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                roblox_creator_overview_url_3="https://create.roblox.com/dashboard/creations/experiences/10170801715/overview",
                roblox_creator_overview_url_4="https://create.roblox.com/dashboard/creations/experiences/10304101434/overview",
                roblox_creator_overview_url_5="https://create.roblox.com/dashboard/creations/experiences/10403337696/overview",
                roblox_creator_overview_url_6="https://create.roblox.com/dashboard/creations/experiences/10767359040/overview",
                roblox_creator_overview_url_7="https://create.roblox.com/dashboard/creations/experiences/10770631902/overview",
                feishu_project_metrics_spreadsheet_title="Shoot Or Shot",
                feishu_project_metrics_3_spreadsheet_title="Troll ur friends",
                feishu_project_metrics_4_spreadsheet_title="Soccer RNG",
                feishu_project_metrics_5_spreadsheet_title="soccer大亨版",
            )
        )

        self.assertEqual(
            ["9682356542", "10170801715", "10304101434", "10403337696", "10767359040", "10770631902"],
            [item.project_id for item in variables],
        )
        self.assertEqual(
            ["Shoot Or Shot", "Troll ur friends", "Soccer RNG", "soccer大亨版", "Throw friend", "Cook zombies"],
            [item.spreadsheet_title for item in variables],
        )
        self.assertEqual(
            [
                "FEISHU_PROJECT_METRICS_SPREADSHEET_TOKEN",
                "FEISHU_PROJECT_METRICS_3_SPREADSHEET_TOKEN",
                "FEISHU_PROJECT_METRICS_4_SPREADSHEET_TOKEN",
                "FEISHU_PROJECT_METRICS_5_SPREADSHEET_TOKEN",
                "FEISHU_PROJECT_METRICS_6_SPREADSHEET_TOKEN",
                "FEISHU_PROJECT_METRICS_7_SPREADSHEET_TOKEN",
            ],
            [item.spreadsheet_token_variable_name for item in variables],
        )

    def test_throw_friend_and_cook_zombies_start_dates(self) -> None:
        # Throw friend 的峰值 PCU 从 12-05 才有数据，所以起始日比 Cook zombies 晚一天。
        for project_id, expected in (
            ("10767359040", date(2026, 12, 5)),
            ("10770631902", date(2026, 12, 4)),
        ):
            with self.subTest(project_id=project_id):
                self.assertEqual(expected, get_project_start_date(project_id))

    def test_build_project_metrics_values_follows_expected_column_order(self) -> None:
        record = ProjectDailyMetricsRecord(
            report_date="2026-03-12",
            peak_ccu="2,345",
            average_session_time="18m 30s",
            average_session_time_rank="82th",
            day1_retention="31%",
            day1_retention_rank="71th",
            day7_retention="12%",
            day7_retention_rank="63th",
            arpdau="$0.12",
            payer_conversion_rate="2.5%",
            payer_conversion_rate_rank="58th",
            arppu="$8.90",
            arppu_rank="76th",
            qptr="4.2",
            ptr="5.2%",
            dptr="1.2%",
            five_minute_retention="40%",
            home_recommendations="98",
            home_recommendation_new_users="44",
            sponsored_ads_new_users="6",
            client_crash_rate="0.12%",
            tablet_memory_gb="0.75 GB",
            pc_memory_gb="2 GB",
            phone_memory_gb="1.5 GB",
            client_frame_rate="59.5 FPS",
            server_crashes="2",
            server_memory="512 MB",
            server_frame_rate="60 FPS",
            project_id="9682356542",
            source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
            fetched_at="2026-03-12T01:02:03Z",
        )

        row = build_project_metrics_values(record)

        self.assertEqual("2026-03-12（周四）", row[0])
        self.assertEqual("2,345", row[1])
        self.assertEqual("18m 30s", row[2])
        self.assertEqual("82th", row[3])
        self.assertEqual("71th", row[5])
        self.assertEqual("63th", row[7])
        self.assertEqual("$0.12", row[8])
        self.assertEqual("58th", row[10])
        self.assertEqual("$8.90", row[11])
        self.assertEqual("76th", row[12])
        self.assertEqual("4.2", row[_column("QPTR")])
        self.assertEqual("5.2%", row[_column("PTR")])
        self.assertEqual("1.2%", row[_column("DPTR")])
        self.assertEqual("44", row[_column("推荐新增")])
        self.assertEqual("6", row[_column("广告新增")])
        self.assertEqual("0.12%", row[_column("崩溃率")])
        self.assertEqual("0.75 GB", row[_column("平板内存")])
        self.assertEqual("2 GB", row[_column("PC内存")])
        self.assertEqual("1.5 GB", row[_column("手机内存")])
        self.assertEqual("59.5 FPS", row[_column("移动端帧率")])
        self.assertEqual("2", row[_column("服务器崩溃数")])
        self.assertEqual("512 MB", row[_column("服务器内存")])
        self.assertEqual("60 FPS", row[_column("服务器帧率")])
        self.assertEqual("2026-03-12T01:02:03Z", row[_column("更新时间")])

    def test_build_project_metrics_table_keeps_numeric_arppu_value(self) -> None:
        row = [""] * len(PROJECT_METRICS_HEADERS)
        row[0] = "2026-06-01（周一）"
        row[PROJECT_METRICS_HEADERS.index("付费用户平均收入")] = "249.7"
        existing_rows = [PROJECT_METRICS_HEADERS.copy(), row]

        table_state = build_project_metrics_table(existing_rows, [])

        self.assertEqual("249.7", table_state.rows[1][PROJECT_METRICS_HEADERS.index("付费用户平均收入")])

    def test_build_project_metrics_table_adds_rows_in_date_desc_order(self) -> None:
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-10",
                peak_ccu="200",
                average_session_time="10m",
                day1_retention="30%",
                day7_retention="10%",
                payer_conversion_rate="2%",
                arppu="$5.00",
                qptr="3%",
                five_minute_retention="35%",
                home_recommendations="50",
                client_crash_rate="0.10%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
            ProjectDailyMetricsRecord(
                report_date="2026-03-12",
                peak_ccu="220",
                average_session_time="12m",
                day1_retention="32%",
                day7_retention="12%",
                payer_conversion_rate="2.2%",
                arppu="$6.00",
                qptr="4%",
                five_minute_retention="37%",
                home_recommendations="60",
                client_crash_rate="0.11%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        table_state = build_project_metrics_table([], records)

        self.assertEqual(PROJECT_METRICS_HEADERS, table_state.rows[0])
        self.assertEqual(["2026-03-12（周四）", "2026-03-10（周二）"], [row[0] for row in table_state.rows[1:]])

    def test_build_project_metrics_table_merges_existing_rows_without_clearing_history(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-11", "200"] + [""] * (len(PROJECT_METRICS_HEADERS) - 3) + ["2026-03-11T01:02:03Z"],
            ["2026-03-10", "180"] + [""] * (len(PROJECT_METRICS_HEADERS) - 3) + ["2026-03-10T01:02:03Z"],
        ]
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-12",
                peak_ccu="220",
                average_session_time="12m",
                day1_retention="32%",
                day7_retention="12%",
                payer_conversion_rate="2.2%",
                arppu="$6.00",
                qptr="4%",
                five_minute_retention="37%",
                home_recommendations="60",
                client_crash_rate="0.11%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
            ProjectDailyMetricsRecord(
                report_date="2026-03-11",
                peak_ccu="230",
                average_session_time="13m",
                day1_retention="33%",
                day7_retention="13%",
                payer_conversion_rate="2.3%",
                arppu="$6.50",
                qptr="4.5%",
                five_minute_retention="38%",
                home_recommendations="61",
                client_crash_rate="0.09%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        table_state = build_project_metrics_table(existing_rows, records)

        self.assertEqual(
            ["2026-03-12（周四）", "2026-03-11（周三）", "2026-03-10（周二）"],
            [row[0] for row in table_state.rows[1:]],
        )
        self.assertEqual("200", table_state.rows[2][1])
        self.assertEqual("13m", table_state.rows[2][2])
        self.assertEqual("180", table_state.rows[3][1])

    def test_build_project_metrics_table_clears_existing_value_when_new_value_missing(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-11", "200", "15m", "", "31%"] + [""] * (len(PROJECT_METRICS_HEADERS) - 6) + ["2026-03-11T01:02:03Z"],
        ]
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-11",
                peak_ccu="230",
                average_session_time="",
                day1_retention="",
                day7_retention="",
                payer_conversion_rate="",
                arppu="",
                qptr="",
                five_minute_retention="",
                home_recommendations="",
                client_crash_rate="",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        table_state = build_project_metrics_table(existing_rows, records)

        self.assertEqual("2026-03-11（周三）", table_state.rows[1][0])
        self.assertEqual("200", table_state.rows[1][1])
        self.assertEqual("15m", table_state.rows[1][2])
        self.assertEqual("31%", table_state.rows[1][4])
        self.assertEqual("2026-03-11T01:02:03Z", table_state.rows[1][_column("更新时间")])

    def test_build_project_metrics_rebuild_rows_pads_blank_rows_to_fixed_height(self) -> None:
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-12",
                peak_ccu="220",
                average_session_time="12m",
                day1_retention="32%",
                day7_retention="12%",
                payer_conversion_rate="2.2%",
                arppu="$6.00",
                qptr="4%",
                five_minute_retention="37%",
                home_recommendations="60",
                client_crash_rate="0.11%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        rows = build_project_metrics_rebuild_rows([], records, total_rows=5)

        self.assertEqual(5, len(rows))
        self.assertEqual(PROJECT_METRICS_HEADERS, rows[0])
        self.assertEqual("2026-03-12（周四）", rows[1][0])
        self.assertEqual([""] * len(PROJECT_METRICS_HEADERS), rows[-1])

    def test_build_project_metrics_rebuild_rows_preserves_existing_non_empty_cells(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-11（周三）", "200", "15m", "82th", "31%", "71th", "", "", "", "", "", "", "", "4.5%", "", "", "", "88", "44", "6", "0.10%", "0.75 GB", "2 GB", "1.5 GB", "58 FPS", "1", "512 MB", "60 FPS", "2026-03-11T01:02:03Z"],
        ]
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-11",
                peak_ccu="",
                average_session_time="",
                day1_retention="",
                day7_retention="",
                payer_conversion_rate="",
                arppu="",
                qptr="",
                five_minute_retention="",
                home_recommendations="",
                client_crash_rate="",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        rows = build_project_metrics_rebuild_rows(existing_rows, records, total_rows=3)

        self.assertEqual("2026-03-11（周三）", rows[1][0])
        self.assertEqual("200", rows[1][1])
        self.assertEqual("15m", rows[1][2])
        self.assertEqual("82th", rows[1][3])
        self.assertEqual("31%", rows[1][4])
        self.assertEqual("71th", rows[1][5])
        self.assertEqual("4.5%", rows[1][_column("QPTR")])
        self.assertEqual("88", rows[1][_column("Home Recommendation数量")])
        self.assertEqual("44", rows[1][_column("推荐新增")])
        self.assertEqual("6", rows[1][_column("广告新增")])
        self.assertEqual("0.10%", rows[1][_column("崩溃率")])
        self.assertEqual("0.75 GB", rows[1][_column("平板内存")])
        self.assertEqual("2 GB", rows[1][_column("PC内存")])
        self.assertEqual("1.5 GB", rows[1][_column("手机内存")])
        self.assertEqual("58 FPS", rows[1][_column("移动端帧率")])
        self.assertEqual("1", rows[1][_column("服务器崩溃数")])
        self.assertEqual("512 MB", rows[1][_column("服务器内存")])
        self.assertEqual("60 FPS", rows[1][_column("服务器帧率")])
        self.assertEqual("2026-03-11T01:02:03Z", rows[1][_column("更新时间")])

    def test_build_project_metrics_query_dates_refreshes_complete_existing_overview_rows(self) -> None:
        complete_row = [
            "2026-03-11（周三）",
            "200",
            "15m",
            "82th",
            "31%",
            "71th",
            "10%",
            "63th",
            "$0.10",
            "2.3%",
            "58th",
            "$6.50",
            "76th",
            "4.5%",
            "5.1%",
            "1.1%",
            "38%",
            "61",
            "45",
            "7",
            "0.09%",
            "0.75 GB",
            "2 GB",
            "1.5 GB",
            "58 FPS",
            "1",
            "512 MB",
            "60 FPS",
            "2026-03-12T01:02:03Z",
        ]
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            complete_row,
            ["2026-03-10（周二）", "180"] + [""] * (len(PROJECT_METRICS_HEADERS) - 2),
        ]

        query_dates = build_project_metrics_query_dates(
            existing_rows,
            date(2026, 3, 9),
            date(2026, 3, 12),
            max_data_rows=4,
        )

        self.assertEqual(
            (date(2026, 3, 9), date(2026, 3, 10), date(2026, 3, 11), date(2026, 3, 12)),
            query_dates,
        )

    def test_build_project_metrics_query_plan_forces_overview_fields_for_complete_existing_rows(self) -> None:
        complete_row = [
            "2026-03-11（周三）",
            "200",
            "15m",
            "82th",
            "31%",
            "71th",
            "10%",
            "63th",
            "$0.10",
            "2.3%",
            "58th",
            "249.7",
            "76th",
            "4.5%",
            "5.1%",
            "1.1%",
            "38%",
            "61",
            "45",
            "7",
            "0.09%",
            "0.75 GB",
            "2 GB",
            "1.5 GB",
            "58 FPS",
            "1",
            "512 MB",
            "60 FPS",
            "2026-03-12T01:02:03Z",
        ]

        query_plan = build_project_metrics_query_plan(
            [PROJECT_METRICS_HEADERS.copy(), complete_row],
            date(2026, 3, 11),
            date(2026, 3, 11),
            max_data_rows=1,
        )

        self.assertEqual(
            (
                "average_session_time",
                "average_session_time_rank",
                "day1_retention",
                "day1_retention_rank",
                "day7_retention",
                "day7_retention_rank",
                "payer_conversion_rate",
                "payer_conversion_rate_rank",
                "arppu",
                "arppu_rank",
                "qptr",
                "ptr",
                "dptr",
            ),
            query_plan[date(2026, 3, 11)],
        )

    def test_build_project_metrics_query_plan_tracks_missing_fields_per_date(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-10（周二）", "180"] + [""] * (len(PROJECT_METRICS_HEADERS) - 2),
        ]

        query_plan = build_project_metrics_query_plan(
            existing_rows,
            date(2026, 3, 10),
            date(2026, 3, 10),
            max_data_rows=1,
        )

        self.assertNotIn("peak_ccu", query_plan[date(2026, 3, 10)])
        self.assertIn("average_session_time", query_plan[date(2026, 3, 10)])
        self.assertIn("day1_retention", query_plan[date(2026, 3, 10)])

    def test_old_memory_percentages_are_cleared_and_scheduled_for_gb_backfill(self) -> None:
        old_row = [""] * len(PROJECT_METRICS_HEADERS)
        old_row[_column("日期")] = "2026-03-10（周二）"
        old_row[_column("平板内存")] = "42%"
        old_row[_column("PC内存")] = "55%"
        old_row[_column("手机内存")] = "61%"
        existing_rows = [PROJECT_METRICS_HEADERS.copy(), old_row]

        table_state = build_project_metrics_table(existing_rows, [])
        query_plan = build_project_metrics_query_plan(
            existing_rows,
            date(2026, 3, 10),
            date(2026, 3, 10),
            max_data_rows=1,
        )

        self.assertEqual("", table_state.rows[1][_column("平板内存")])
        self.assertEqual("", table_state.rows[1][_column("PC内存")])
        self.assertEqual("", table_state.rows[1][_column("手机内存")])
        self.assertIn("tablet_memory_gb", query_plan[date(2026, 3, 10)])
        self.assertIn("pc_memory_gb", query_plan[date(2026, 3, 10)])
        self.assertIn("phone_memory_gb", query_plan[date(2026, 3, 10)])

    def test_old_byte_scaled_memory_gb_values_are_cleared_and_scheduled_for_backfill(self) -> None:
        old_row = [""] * len(PROJECT_METRICS_HEADERS)
        old_row[_column("日期")] = "2026-03-10（周二）"
        old_row[_column("平板内存")] = "1098008.25 GB"
        old_row[_column("PC内存")] = "2307574.38 GB"
        old_row[_column("手机内存")] = "968724.98 GB"
        existing_rows = [PROJECT_METRICS_HEADERS.copy(), old_row]

        table_state = build_project_metrics_table(existing_rows, [])
        query_plan = build_project_metrics_query_plan(
            existing_rows,
            date(2026, 3, 10),
            date(2026, 3, 10),
            max_data_rows=1,
        )

        self.assertEqual("", table_state.rows[1][_column("平板内存")])
        self.assertEqual("", table_state.rows[1][_column("PC内存")])
        self.assertEqual("", table_state.rows[1][_column("手机内存")])
        self.assertIn("tablet_memory_gb", query_plan[date(2026, 3, 10)])
        self.assertIn("pc_memory_gb", query_plan[date(2026, 3, 10)])
        self.assertIn("phone_memory_gb", query_plan[date(2026, 3, 10)])

    def test_old_all_platform_frame_rate_is_cleared_and_scheduled_for_phone_backfill(self) -> None:
        old_headers = PROJECT_METRICS_HEADERS.copy()
        old_headers[_column("移动端帧率")] = "客户端帧率"
        old_row = [""] * len(old_headers)
        old_row[_column("日期")] = "2026-03-10（周二）"
        old_row[_column("移动端帧率")] = "58 FPS"
        old_row[_column("服务器崩溃数")] = "2"
        old_row[_column("服务器内存")] = "512 MB"
        old_row[_column("服务器帧率")] = "60 FPS"
        existing_rows = [old_headers, old_row]

        table_state = build_project_metrics_table(existing_rows, [])
        query_plan = build_project_metrics_query_plan(
            existing_rows,
            date(2026, 3, 10),
            date(2026, 3, 10),
            max_data_rows=1,
        )

        self.assertEqual("移动端帧率", table_state.rows[0][_column("移动端帧率")])
        self.assertEqual("", table_state.rows[1][_column("移动端帧率")])
        self.assertEqual("2", table_state.rows[1][_column("服务器崩溃数")])
        self.assertEqual("512 MB", table_state.rows[1][_column("服务器内存")])
        self.assertEqual("60 FPS", table_state.rows[1][_column("服务器帧率")])
        self.assertIn("client_frame_rate", query_plan[date(2026, 3, 10)])

    def test_build_project_metrics_rank_color_cells_maps_thresholds_and_gradients(self) -> None:
        rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-12", "", "", "90th", "", "50th", "", "25th", "", "", "0th", "", "同类 70th"] + [""] * (len(PROJECT_METRICS_HEADERS) - 13),
            ["2026-03-11", "", "", "10th", "", "40th", "", "bad", "", "", "", "", "-3th"] + [""] * (len(PROJECT_METRICS_HEADERS) - 13),
        ]

        cells = build_project_metrics_rank_color_cells(rows)

        self.assertEqual(
            [
                (2, "D", "#237804"),
                (2, "F", "#7fcf7a"),
                (2, "H", "#faad14"),
                (2, "K", "#f54a45"),
                (2, "M", "#51a43f"),
                (3, "D", "#f77231"),
                (3, "F", "#b0c151"),
                (3, "M", "#f54a45"),
            ],
            [(cell.row_index, cell.column_letter, cell.color) for cell in cells],
        )

    def test_build_project_metrics_table_updates_existing_rows_with_weekday_suffix(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            [
                "2026-03-11（周三）",
                "200",
                "old 10m",
                "10th",
                "old 1%",
                "11th",
                "old 2%",
                "12th",
                "$0.01",
                "old 3%",
                "13th",
                "old arppu",
                "14th",
                "old qptr",
            ] + [""] * (len(PROJECT_METRICS_HEADERS) - 15) + ["2026-03-11T01:02:03Z"],
        ]
        records = [
            ProjectDailyMetricsRecord(
                report_date="2026-03-11",
                peak_ccu="230",
                average_session_time="13m",
                average_session_time_rank="61th",
                day1_retention="33%",
                day1_retention_rank="99th",
                day7_retention="13%",
                day7_retention_rank="18th",
                payer_conversion_rate="2.3%",
                payer_conversion_rate_rank="0th",
                arppu="249.7",
                arppu_rank="0th",
                qptr="4.5%",
                ptr="5.5%",
                dptr="1.5%",
                five_minute_retention="38%",
                home_recommendations="61",
                client_crash_rate="0.09%",
                project_id="9682356542",
                source_url="https://create.roblox.com/dashboard/creations/experiences/9682356542/overview",
                fetched_at="2026-03-12T01:02:03Z",
            ),
        ]

        table_state = build_project_metrics_table(existing_rows, records)

        self.assertEqual("2026-03-11（周三）", table_state.rows[1][0])
        self.assertEqual("200", table_state.rows[1][1])
        self.assertEqual("13m", table_state.rows[1][2])
        self.assertEqual("61th", table_state.rows[1][3])
        self.assertEqual("33%", table_state.rows[1][4])
        self.assertEqual("99th", table_state.rows[1][5])
        self.assertEqual("13%", table_state.rows[1][6])
        self.assertEqual("18th", table_state.rows[1][7])
        self.assertEqual("$0.01", table_state.rows[1][8])
        self.assertEqual("2.3%", table_state.rows[1][9])
        self.assertEqual("0th", table_state.rows[1][10])
        self.assertEqual("249.7", table_state.rows[1][11])
        self.assertEqual("0th", table_state.rows[1][12])
        self.assertEqual("4.5%", table_state.rows[1][_column("QPTR")])
        self.assertEqual("5.5%", table_state.rows[1][_column("PTR")])
        self.assertEqual("1.5%", table_state.rows[1][_column("DPTR")])

    def test_build_project_metrics_table_migrates_legacy_header_rows_by_semantics(self) -> None:
        existing_rows = [
            LEGACY_PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-10", "200", "10m", "30%", "10%", "2%", "$5.00", "3%", "35%", "50", "0.10%", "2026-03-10T01:02:03Z"],
        ]

        table_state = build_project_metrics_table(existing_rows, [])

        self.assertEqual("2026-03-10（周二）", table_state.rows[1][0])
        self.assertEqual("200", table_state.rows[1][1])
        self.assertEqual("10m", table_state.rows[1][2])
        self.assertEqual("", table_state.rows[1][3])
        self.assertEqual("30%", table_state.rows[1][4])
        self.assertEqual("", table_state.rows[1][5])
        self.assertEqual("10%", table_state.rows[1][6])
        self.assertEqual("", table_state.rows[1][7])
        self.assertEqual("", table_state.rows[1][8])
        self.assertEqual("2%", table_state.rows[1][9])
        self.assertEqual("", table_state.rows[1][10])
        self.assertEqual("$5.00", table_state.rows[1][11])
        self.assertEqual("", table_state.rows[1][12])
        self.assertEqual("3%", table_state.rows[1][_column("QPTR")])
        self.assertEqual("", table_state.rows[1][_column("PTR")])
        self.assertEqual("", table_state.rows[1][_column("DPTR")])
        self.assertEqual("35%", table_state.rows[1][_column("五分钟留存")])
        self.assertEqual("50", table_state.rows[1][_column("Home Recommendation数量")])
        self.assertEqual("", table_state.rows[1][_column("推荐新增")])
        self.assertEqual("", table_state.rows[1][_column("广告新增")])
        self.assertEqual("0.10%", table_state.rows[1][_column("崩溃率")])
        self.assertEqual("", table_state.rows[1][_column("平板内存")])
        self.assertEqual("", table_state.rows[1][_column("PC内存")])
        self.assertEqual("", table_state.rows[1][_column("手机内存")])
        self.assertEqual("", table_state.rows[1][_column("移动端帧率")])
        self.assertEqual("", table_state.rows[1][_column("服务器崩溃数")])
        self.assertEqual("", table_state.rows[1][_column("服务器内存")])
        self.assertEqual("", table_state.rows[1][_column("服务器帧率")])
        self.assertEqual("2026-03-10T01:02:03Z", table_state.rows[1][_column("更新时间")])

    def test_build_project_metrics_table_repairs_shifted_legacy_rows_under_new_header(self) -> None:
        existing_rows = [
            PROJECT_METRICS_HEADERS.copy(),
            ["2026-03-10", "200", "10m", "30%", "10%", "2%", "$5.00", "3%", "35%", "50", "0.10%", "2026-03-10T01:02:03Z", "", "", "", "", ""],
        ]

        table_state = build_project_metrics_table(existing_rows, [])

        self.assertEqual("2026-03-10（周二）", table_state.rows[1][0])
        self.assertEqual("200", table_state.rows[1][1])
        self.assertEqual("10m", table_state.rows[1][2])
        self.assertEqual("", table_state.rows[1][3])
        self.assertEqual("30%", table_state.rows[1][4])
        self.assertEqual("", table_state.rows[1][5])
        self.assertEqual("10%", table_state.rows[1][6])
        self.assertEqual("", table_state.rows[1][7])
        self.assertEqual("", table_state.rows[1][8])
        self.assertEqual("2%", table_state.rows[1][9])
        self.assertEqual("", table_state.rows[1][10])
        self.assertEqual("$5.00", table_state.rows[1][11])
        self.assertEqual("", table_state.rows[1][12])
        self.assertEqual("3%", table_state.rows[1][_column("QPTR")])
        self.assertEqual("", table_state.rows[1][_column("PTR")])
        self.assertEqual("", table_state.rows[1][_column("DPTR")])
        self.assertEqual("35%", table_state.rows[1][_column("五分钟留存")])
        self.assertEqual("50", table_state.rows[1][_column("Home Recommendation数量")])
        self.assertEqual("", table_state.rows[1][_column("推荐新增")])
        self.assertEqual("", table_state.rows[1][_column("广告新增")])
        self.assertEqual("0.10%", table_state.rows[1][_column("崩溃率")])
        self.assertEqual("", table_state.rows[1][_column("平板内存")])
        self.assertEqual("", table_state.rows[1][_column("PC内存")])
        self.assertEqual("", table_state.rows[1][_column("手机内存")])
        self.assertEqual("", table_state.rows[1][_column("移动端帧率")])
        self.assertEqual("", table_state.rows[1][_column("服务器崩溃数")])
        self.assertEqual("", table_state.rows[1][_column("服务器内存")])
        self.assertEqual("", table_state.rows[1][_column("服务器帧率")])
        self.assertEqual("2026-03-10T01:02:03Z", table_state.rows[1][_column("更新时间")])

    def test_project_metrics_end_column_matches_current_header_count(self) -> None:
        self.assertEqual("AC", get_project_metrics_end_column_letter())

    def test_resolve_project_metrics_column_insert_range_detects_old_schema_once(self) -> None:
        old_rows = [PRE_NEW_USER_PROJECT_METRICS_HEADERS.copy()]

        self.assertEqual((18, 20), resolve_project_metrics_column_insert_range(old_rows))
        self.assertIsNone(resolve_project_metrics_column_insert_range([PROJECT_METRICS_HEADERS.copy()]))

        partially_migrated_header = PRE_NEW_USER_PROJECT_METRICS_HEADERS.copy()
        home_index = partially_migrated_header.index("Home Recommendation数量") + 1
        partially_migrated_header[home_index:home_index] = ["", ""]
        self.assertIsNone(resolve_project_metrics_column_insert_range([partially_migrated_header]))

    def test_build_project_metrics_table_preserves_old_schema_values_after_new_columns(self) -> None:
        old_row = [""] * len(PRE_NEW_USER_PROJECT_METRICS_HEADERS)
        old_row[PRE_NEW_USER_PROJECT_METRICS_HEADERS.index("日期")] = "2026-03-10"
        old_row[PRE_NEW_USER_PROJECT_METRICS_HEADERS.index("Home Recommendation数量")] = "50"
        old_row[PRE_NEW_USER_PROJECT_METRICS_HEADERS.index("崩溃率")] = "0.10%"
        old_row[PRE_NEW_USER_PROJECT_METRICS_HEADERS.index("服务器帧率")] = "60 FPS"
        old_row[PRE_NEW_USER_PROJECT_METRICS_HEADERS.index("更新时间")] = "2026-03-10T01:02:03Z"

        table_state = build_project_metrics_table(
            [PRE_NEW_USER_PROJECT_METRICS_HEADERS.copy(), old_row],
            [],
        )

        self.assertEqual("50", table_state.rows[1][_column("Home Recommendation数量")])
        self.assertEqual("", table_state.rows[1][_column("推荐新增")])
        self.assertEqual("", table_state.rows[1][_column("广告新增")])
        self.assertEqual("0.10%", table_state.rows[1][_column("崩溃率")])
        self.assertEqual("60 FPS", table_state.rows[1][_column("服务器帧率")])
        self.assertEqual("2026-03-10T01:02:03Z", table_state.rows[1][_column("更新时间")])


if __name__ == "__main__":
    unittest.main()
