from __future__ import annotations

import base64
import json
from datetime import date, datetime
from dataclasses import dataclass
from typing import Callable

import requests

from .config import Config
from .project_metrics_sheet import (
    ProjectMetricsRankColorCell,
    get_project_metrics_rank_column_letters,
    get_project_metrics_rank_style_cleanup_column_letters,
)
from .retry import with_retry
from .top_trending_sheet import GameNameHighlightCell, LaunchDateCell, RankChangeCell, ThumbnailCell


class FeishuClientError(RuntimeError):
    pass


@dataclass(frozen=True)
class SpreadsheetInfo:
    spreadsheet_token: str
    sheet_ids: tuple[str, ...]
    url: str


@dataclass(frozen=True)
class SheetInfo:
    sheet_id: str
    title: str


@dataclass
class FeishuClient:
    config: Config
    session: requests.Session | None = None

    def __post_init__(self) -> None:
        if self.session is None:
            self.session = requests.Session()

    def send_group_markdown(self, markdown_text: str) -> None:
        chat_ids = _split_chat_ids(self.config.run_chat_id)
        if chat_ids and self._has_app_credentials():
            self._send_group_text_via_app(markdown_text, chat_ids)
            return

        if not self.config.feishu_bot_webhook:
            return

        self._request_json(
            "POST",
            self.config.feishu_bot_webhook,
            json_payload={
                "msg_type": "text",
                "content": {"text": markdown_text},
            },
            requires_feishu_code=False,
        )

    def send_group_card(self, card_payload: dict[str, object]) -> None:
        """发送飞书卡片消息。"""

        chat_ids = _split_chat_ids(self.config.run_chat_id)
        if chat_ids and self._has_app_credentials():
            self._send_group_card_via_app(card_payload, chat_ids)
            return

        if not self.config.feishu_bot_webhook:
            return

        self._request_json(
            "POST",
            self.config.feishu_bot_webhook,
            json_payload={
                "msg_type": "interactive",
                "card": card_payload,
            },
            requires_feishu_code=False,
        )

    def _has_app_credentials(self) -> bool:
        return bool(self.config.feishu_app_id and self.config.feishu_app_secret)

    def _send_group_text_via_app(self, markdown_text: str, chat_ids: tuple[str, ...]) -> None:
        access_token = self._fetch_tenant_access_token()
        for chat_id in chat_ids:
            self._request_json(
                "POST",
                "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
                json_payload={
                    "receive_id": chat_id,
                    "msg_type": "text",
                    "content": {"text": markdown_text},
                },
                headers={"Authorization": f"Bearer {access_token}"},
                json_transform=_stringify_feishu_content,
            )

    def _send_group_card_via_app(
        self,
        card_payload: dict[str, object],
        chat_ids: tuple[str, ...],
    ) -> None:
        access_token = self._fetch_tenant_access_token()
        for chat_id in chat_ids:
            self._request_json(
                "POST",
                "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id",
                json_payload={
                    "receive_id": chat_id,
                    "msg_type": "interactive",
                    "content": card_payload,
                },
                headers={"Authorization": f"Bearer {access_token}"},
                json_transform=_stringify_feishu_content,
            )

    def create_spreadsheet(self, title: str) -> SpreadsheetInfo:
        access_token = self._fetch_tenant_access_token()
        data = self._request_json(
            "POST",
            "https://open.feishu.cn/open-apis/sheets/v3/spreadsheets",
            json_payload={"title": title},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        spreadsheet = data.get("data", {}).get("spreadsheet", {})
        spreadsheet_token = str(
            spreadsheet.get("spreadsheet_token")
            or spreadsheet.get("spreadsheetToken")
            or data.get("data", {}).get("spreadsheet_token")
            or ""
        )
        if not spreadsheet_token:
            raise FeishuClientError("Feishu spreadsheet response missing spreadsheet token")

        sheet_ids = _extract_sheet_ids(spreadsheet)
        if not sheet_ids:
            sheet_ids = _extract_sheet_ids(data.get("data", {}))
        url = str(spreadsheet.get("url") or _build_spreadsheet_url(spreadsheet_token))
        return SpreadsheetInfo(
            spreadsheet_token=spreadsheet_token,
            sheet_ids=sheet_ids,
            url=url,
        )

    def ensure_sheet_set(
        self,
        spreadsheet_token: str,
        existing_sheet_id: str | None,
        sheet_titles: list[str],
    ) -> tuple[str, ...]:
        if not existing_sheet_id:
            existing_sheets = self.query_sheets(spreadsheet_token)
            if existing_sheets:
                existing_sheet_id = existing_sheets[0].sheet_id

        access_token = self._fetch_tenant_access_token()
        requests_payload: list[dict] = []
        start_index = 0
        created_ids: list[str] = []

        if existing_sheet_id:
            requests_payload.append(
                {
                    "updateSheet": {
                        "properties": {
                            "sheetId": existing_sheet_id,
                            "title": sheet_titles[0],
                            "index": 0,
                        },
                        "fields": "title,index",
                    }
                }
            )
            created_ids.append(existing_sheet_id)
            start_index = 1

        for index, title in enumerate(sheet_titles[start_index:], start=start_index):
            requests_payload.append(
                {
                    "addSheet": {
                        "properties": {
                            "title": title,
                            "index": index,
                        }
                    }
                }
            )

        data = self._request_json(
            "POST",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/sheets_batch_update",
            json_payload={"requests": requests_payload},
            headers={"Authorization": f"Bearer {access_token}"},
        )

        for reply in data.get("data", {}).get("replies", []):
            add_sheet = reply.get("addSheet", {}) if isinstance(reply, dict) else {}
            sheet_id = _extract_sheet_id(add_sheet)
            if sheet_id:
                created_ids.append(sheet_id)

        if len(created_ids) != len(sheet_titles):
            existing_by_title = {
                sheet.title: sheet.sheet_id for sheet in self.query_sheets(spreadsheet_token)
            }
            created_ids = [existing_by_title[title] for title in sheet_titles if title in existing_by_title]
        if len(created_ids) != len(sheet_titles):
            raise FeishuClientError("Feishu sheet setup response missing created sheet ids")

        self.delete_extra_sheets(
            spreadsheet_token,
            keep_sheet_ids=set(created_ids),
        )
        return tuple(created_ids)

    def write_sheet_values(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        values: list[list[object]],
    ) -> None:
        access_token = self._fetch_tenant_access_token()
        column_letter = _column_letter(max((len(row) for row in values), default=1))
        range_ref = f"{sheet_id}!A1:{column_letter}{len(values)}"
        self._request_json(
            "PUT",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/values",
            json_payload={
                "valueRange": {
                    "range": range_ref,
                    "values": _serialize_sheet_values(values),
                }
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def read_sheet_values(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        end_column: str,
        end_row: int,
    ) -> list[list[object]]:
        access_token = self._fetch_tenant_access_token()
        range_ref = f"{sheet_id}!A1:{end_column}{end_row}"
        data = self._request_json(
            "GET",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/values/{range_ref}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        value_range = data.get("data", {}).get("valueRange", {})
        values = value_range.get("values", [])
        if not isinstance(values, list):
            return []
        return [row for row in values if isinstance(row, list)]

    def write_sheet_images(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        cells: list[ThumbnailCell],
    ) -> None:
        if not cells:
            return

        access_token = self._fetch_tenant_access_token()
        max_row_index = 1
        wrote_any_image = False
        for cell in cells:
            encoded_file = self._download_image_as_base64(cell.url)
            if not encoded_file:
                continue
            self._request_json(
                "POST",
                f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/values_image",
                json_payload={
                    "range": f"{sheet_id}!B{cell.row_index}:B{cell.row_index}",
                    "image": encoded_file,
                    "name": f"thumbnail_{cell.row_index}.png",
                },
                headers={"Authorization": f"Bearer {access_token}"},
            )
            wrote_any_image = True
            max_row_index = max(max_row_index, cell.row_index)

        if not wrote_any_image:
            return

        self._set_row_height(
            spreadsheet_token,
            sheet_id,
            start_index=1,
            end_index=max_row_index,
            height=120,
            access_token=access_token,
        )

    def query_sheets(self, spreadsheet_token: str) -> tuple[SheetInfo, ...]:
        access_token = self._fetch_tenant_access_token()
        data = self._request_json(
            "GET",
            f"https://open.feishu.cn/open-apis/sheets/v3/spreadsheets/{spreadsheet_token}/sheets/query",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        sheets = _extract_sheet_infos(data.get("data", {}))
        return tuple(sheets)

    def delete_extra_sheets(self, spreadsheet_token: str, *, keep_sheet_ids: set[str]) -> None:
        existing_sheets = self.query_sheets(spreadsheet_token)
        redundant = [sheet.sheet_id for sheet in existing_sheets if sheet.sheet_id not in keep_sheet_ids]
        if not redundant:
            return

        access_token = self._fetch_tenant_access_token()
        requests_payload = [{"deleteSheet": {"sheetId": sheet_id}} for sheet_id in redundant]
        self._request_json(
            "POST",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/sheets_batch_update",
            json_payload={"requests": requests_payload},
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def update_spreadsheet_title(self, spreadsheet_token: str, title: str) -> None:
        access_token = self._fetch_tenant_access_token()
        self._request_json(
            "PATCH",
            f"https://open.feishu.cn/open-apis/sheets/v3/spreadsheets/{spreadsheet_token}",
            json_payload={"title": title},
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def apply_sheet_layout(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        rank_width: int,
        thumbnail_width: int,
        game_name_width: int,
        genre_width: int,
        online_width: int,
        rank_change_width: int,
        developer_width: int,
    ) -> None:
        self.set_sheet_column_widths(
            spreadsheet_token,
            sheet_id,
            [
                rank_width,
                thumbnail_width,
                game_name_width,
                genre_width,
                online_width,
                rank_change_width,
                None,
                developer_width,
            ],
        )

    def set_sheet_column_widths(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        widths: list[int | None],
    ) -> None:
        access_token = self._fetch_tenant_access_token()
        for column_index, width in enumerate(widths, start=1):
            if width is None:
                continue
            # 飞书 PUT dimension_range 采用 1-based 闭区间 [startIndex, endIndex]，
            # 单列设置列宽必须让 endIndex == startIndex，避免误改下一列或在末列触发 90202 越界。
            self._set_dimension_size(
                spreadsheet_token,
                sheet_id,
                major_dimension="COLUMNS",
                start_index=column_index,
                end_index=column_index,
                fixed_size=width,
                access_token=access_token,
            )

    def insert_sheet_columns(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        start_index: int,
        end_index: int,
    ) -> None:
        """按 0-based 半开区间插入列，并让原有列连同格式整体右移。"""

        if start_index < 0 or end_index <= start_index:
            raise ValueError("Invalid Feishu column insertion range")
        access_token = self._fetch_tenant_access_token()
        self._request_json(
            "POST",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/insert_dimension_range",
            json_payload={
                "dimension": {
                    "sheetId": sheet_id,
                    "majorDimension": "COLUMNS",
                    "startIndex": start_index,
                    "endIndex": end_index,
                },
                "inheritStyle": "BEFORE",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def reset_sheet_font_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        row_count: int,
    ) -> None:
        if row_count < 2:
            return
        self._apply_font_colors(
            spreadsheet_token,
            [(f"{sheet_id}!C2:I{row_count}", "black")],
        )

    def apply_rank_change_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        cells: list[RankChangeCell],
    ) -> None:
        self._apply_font_colors(
            spreadsheet_token,
            [
                (f"{sheet_id}!F{cell.row_index}:F{cell.row_index}", cell.color)
                for cell in cells
            ],
        )

    def apply_launch_date_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        cells: list[LaunchDateCell],
    ) -> None:
        self._apply_font_colors(
            spreadsheet_token,
            [
                (f"{sheet_id}!I{cell.row_index}:I{cell.row_index}", cell.color)
                for cell in cells
            ],
        )

    def apply_game_name_highlight_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        cells: list[GameNameHighlightCell],
    ) -> None:
        self._apply_font_colors(
            spreadsheet_token,
            [
                (f"{sheet_id}!C{cell.row_index}:C{cell.row_index}", cell.color)
                for cell in cells
            ],
        )

    def reset_project_metrics_rank_font_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        row_count: int,
    ) -> None:
        """将项目日报排名列字体颜色重置为黑色，避免旧颜色残留。"""

        if row_count < 2:
            return
        self._apply_font_colors(
            spreadsheet_token,
            [
                (f"{sheet_id}!{column_letter}2:{column_letter}{row_count}", "black")
                for column_letter in get_project_metrics_rank_style_cleanup_column_letters()
            ],
        )

    def apply_project_metrics_rank_font_colors(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        cells: list[ProjectMetricsRankColorCell],
    ) -> None:
        """按项目日报排名单元格的渐变色更新字体颜色。"""

        self._apply_font_colors(
            spreadsheet_token,
            [
                (
                    f"{sheet_id}!{cell.column_letter}{cell.row_index}:{cell.column_letter}{cell.row_index}",
                    cell.color,
                )
                for cell in cells
            ],
        )

    def apply_project_metrics_rank_bold(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        row_count: int,
    ) -> None:
        """将项目日报排名列数据区字体设置为加粗，并清理旧排名列粗体残留。"""

        if row_count < 2:
            return
        self._apply_cell_styles(
            spreadsheet_token,
            [
                (
                    [
                        f"{sheet_id}!{column_letter}2:{column_letter}{row_count}"
                        for column_letter in get_project_metrics_rank_style_cleanup_column_letters()
                    ],
                    {"font": {"bold": False}},
                ),
                (
                    [
                        f"{sheet_id}!{column_letter}2:{column_letter}{row_count}"
                        for column_letter in get_project_metrics_rank_column_letters()
                    ],
                    {"font": {"bold": True}},
                )
            ],
        )

    def _apply_font_colors(
        self,
        spreadsheet_token: str,
        range_colors: list[tuple[str, str]],
    ) -> None:
        if not range_colors:
            return

        grouped_ranges: dict[str, list[str]] = {}
        for range_ref, color in range_colors:
            fore_color = _normalize_font_color(color)
            if not fore_color:
                continue
            grouped_ranges.setdefault(fore_color, []).append(range_ref)

        self._apply_cell_styles(
            spreadsheet_token,
            [
                (ranges, {"foreColor": fore_color})
                for fore_color, ranges in grouped_ranges.items()
                if ranges
            ],
        )

    def _apply_cell_styles(
        self,
        spreadsheet_token: str,
        range_styles: list[tuple[list[str], dict[str, object]]],
    ) -> None:
        payload = {
            "data": [
                {"ranges": ranges, "style": style}
                for ranges, style in range_styles
                if ranges and style
            ]
        }
        if not payload["data"]:
            return

        access_token = self._fetch_tenant_access_token()
        self._request_json(
            "PUT",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/styles_batch_update",
            json_payload=payload,
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def _download_image_as_base64(self, url: str) -> str:
        def _call() -> str:
            assert self.session is not None
            response = self.session.request(
                method="GET",
                url=url,
                timeout=self.config.request_timeout_seconds,
            )
            if response.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {response.status_code}: {response.text[:400]}",
                    response=response,
                )
            return base64.b64encode(response.content).decode("ascii")

        try:
            return with_retry(
                _call,
                attempts=self.config.retry_max_attempts,
                base_backoff_seconds=self.config.retry_backoff_seconds,
                is_retryable=_is_retryable_exception,
            )
        except Exception:
            return ""

    def _set_row_height(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        start_index: int,
        end_index: int,
        height: int,
        access_token: str,
    ) -> None:
        self._set_dimension_size(
            spreadsheet_token,
            sheet_id,
            major_dimension="ROWS",
            start_index=start_index,
            end_index=end_index,
            fixed_size=height,
            access_token=access_token,
        )

    def _set_dimension_size(
        self,
        spreadsheet_token: str,
        sheet_id: str,
        *,
        major_dimension: str,
        start_index: int,
        end_index: int,
        fixed_size: int,
        access_token: str,
    ) -> None:
        self._request_json(
            "PUT",
            f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{spreadsheet_token}/dimension_range",
            json_payload={
                "dimension": {
                    "sheetId": sheet_id,
                    "majorDimension": major_dimension,
                    "startIndex": start_index,
                    "endIndex": end_index,
                },
                "dimensionProperties": {
                    "fixedSize": fixed_size,
                },
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def _fetch_tenant_access_token(self) -> str:
        data = self._request_json(
            "POST",
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json_payload={
                "app_id": self.config.feishu_app_id,
                "app_secret": self.config.feishu_app_secret,
            },
        )
        token = data.get("tenant_access_token", "")
        if not token:
            raise FeishuClientError("Feishu auth response missing tenant_access_token")
        return token

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        json_payload: dict | None = None,
        headers: dict[str, str] | None = None,
        json_transform: Callable[[dict | None], dict | None] | None = None,
        requires_feishu_code: bool = True,
    ) -> dict:
        def _call() -> dict:
            assert self.session is not None
            payload = json_transform(json_payload) if json_transform else json_payload
            response = self.session.request(
                method=method,
                url=url,
                json=payload,
                headers=headers,
                timeout=self.config.request_timeout_seconds,
            )
            if response.status_code >= 400:
                raise requests.HTTPError(
                    f"HTTP {response.status_code}: {response.text[:400]}",
                    response=response,
                )
            data = response.json()
            if requires_feishu_code and data.get("code", 0) != 0:
                raise FeishuClientError(f"Feishu API error: {data}")
            return data

        try:
            return with_retry(
                _call,
                attempts=self.config.retry_max_attempts,
                base_backoff_seconds=self.config.retry_backoff_seconds,
                is_retryable=_is_retryable_exception,
            )
        except Exception as exc:  # noqa: BLE001
            raise FeishuClientError(f"Feishu request failed: {url}") from exc


def _is_retryable_exception(exc: Exception) -> bool:
    if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
        return True
    if isinstance(exc, requests.HTTPError):
        response = exc.response
        if response is None:
            return False
        return response.status_code in {408, 409, 425, 429, 500, 502, 503, 504}
    return False


def _normalize_font_color(color: str) -> str:
    """将业务颜色名或十六进制颜色统一为飞书字体颜色值。"""

    color_map = {
        "red": "#f54a45",
        "green": "#00b578",
        "yellow": "#faad14",
        "black": "#000000",
        "gray": "#8c8c8c",
    }
    normalized = color.strip().lower()
    mapped_color = color_map.get(normalized)
    if mapped_color:
        return mapped_color
    if len(normalized) == 7 and normalized.startswith("#"):
        hex_part = normalized[1:]
        if all(character in "0123456789abcdef" for character in hex_part):
            return normalized
    return ""


def _stringify_feishu_content(payload: dict | None) -> dict | None:
    if not payload or "content" not in payload:
        return payload

    transformed = dict(payload)
    transformed["content"] = json.dumps(
        payload["content"],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return transformed


def _split_chat_ids(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _extract_sheet_id(payload: dict) -> str:
    sheet_ids = _extract_sheet_ids(payload)
    if sheet_ids:
        return sheet_ids[0]
    return ""


def _extract_sheet_ids(payload: dict) -> tuple[str, ...]:
    sheets = payload.get("sheets")
    result: list[str] = []
    if isinstance(sheets, list) and sheets:
        first = sheets[0]
        for item in sheets:
            value = _extract_single_sheet_id(item)
            if value:
                result.append(value)
        if result:
            return tuple(result)

    value = _extract_single_sheet_id(payload)
    if value:
        return (value,)
    return ()


def _extract_sheet_infos(payload: dict) -> list[SheetInfo]:
    sheets = payload.get("sheets")
    if not isinstance(sheets, list):
        return []

    result: list[SheetInfo] = []
    for item in sheets:
        if not isinstance(item, dict):
            continue
        sheet_id = _extract_single_sheet_id(item)
        properties = item.get("properties")
        title = ""
        if isinstance(properties, dict):
            title = str(properties.get("title", ""))
        if not title:
            title = str(item.get("title", ""))
        if sheet_id:
            result.append(SheetInfo(sheet_id=sheet_id, title=title))
    return result


def _extract_single_sheet_id(payload: dict) -> str:
    properties = payload.get("properties")
    if isinstance(properties, dict):
        value = properties.get("sheet_id") or properties.get("sheetId")
        if value:
            return str(value)

    value = payload.get("sheet_id") or payload.get("sheetId")
    if value:
        return str(value)
    return ""


def _build_spreadsheet_url(spreadsheet_token: str) -> str:
    return f"https://feishu.cn/sheets/{spreadsheet_token}"


def _column_letter(index: int) -> str:
    value = max(1, index)
    letters: list[str] = []
    while value > 0:
        value, remainder = divmod(value - 1, 26)
        letters.append(chr(65 + remainder))
    return "".join(reversed(letters))


def _column_index(column_letters: str) -> int:
    value = 0
    for character in column_letters.upper():
        if not character.isalpha():
            continue
        value = value * 26 + (ord(character) - 64)
    return value


def _serialize_sheet_values(values: list[list[object]]) -> list[list[object]]:
    return [[_serialize_sheet_cell(cell) for cell in row] for row in values]


def _serialize_sheet_cell(cell: object) -> object:
    if isinstance(cell, datetime):
        return cell.date().isoformat()
    if isinstance(cell, date):
        return cell.isoformat()
    return cell
