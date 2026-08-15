"""
통일부 북한 용어 MCP 서버

환경변수:
  NK_API_KEY        — 북한 용어사전 / 남북한 언어비교 API 키
  NK_API_KEY_SEARCH — 북한정보포털 통합검색 API 키 (보관용, 현재 미사용)

실제 호출 API (2개):
  1. 북한 용어사전   — 정확 일치 용어명 검색
  2. 남북한 언어비교 — 남한 대응어 검색

비고:
  통합검색 API는 데이터량 10건(1990년대 자료 위주)으로 확인되어
  폴백에서 제외함 (2026-08-15 검증)
  코드는 fetch_integrated_search()로 보존, 기본 흐름에서 호출 안 됨.
"""

import asyncio
import os
import re
import urllib.parse
from typing import Any

import requests as http_requests
from mcp.server import Server, NotificationOptions
from mcp.server.stdio import stdio_server
from mcp.server.models import InitializationOptions
from mcp import types

# ── 인증키 ──────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

_DICT_KEY = os.getenv("NK_API_KEY", "")
_SEARCH_KEY_RAW = os.getenv("NK_API_KEY_SEARCH", "")
_SEARCH_KEY_ENC = urllib.parse.quote(_SEARCH_KEY_RAW, safe="")

# ── 엔드포인트 ───────────────────────────────────────────────────────────────
NK_DICTIONARY_URL   = "https://apis.data.go.kr/1250000/nkword/getNkword"
NK_LANG_COMPARE_URL = "https://apis.data.go.kr/1250000/nskwordcmp/getNskwordCmp"
NK_SEARCH_URL       = "https://apis.data.go.kr/1250000/search/getSearch"  # 미사용

# 통합검색 필수 파라미터 조합 (보관용)
_SEARCH_CL_THEMA = [
    ("동향", "1"), ("동향", "2"), ("동향", "3"), ("동향", "4"), ("동향", "5"),
    ("개황", "1"), ("개황", "2"), ("개황", "3"), ("개황", "4"), ("개황", "5"),
]

MAX_RESULTS = 2
TIMEOUT = 30


# ── 헬퍼 ────────────────────────────────────────────────────────────────────

def _build_url_dict(base_url: str, **params) -> str:
    """기존 두 API: key를 raw로 URL에 직접 삽입 (이중인코딩 방지)"""
    query = urllib.parse.urlencode(params)
    return f"{base_url}?serviceKey={_DICT_KEY}&{query}"


def _build_url_search(**params) -> str:
    """
    통합검색 API 전용 URL 빌더 (보관용 — 기본 흐름에서 미호출)
    ServiceKey(대문자), type=json 미지원, 한글 raw 삽입 필요
    """
    parts = [f"{k}={v}" for k, v in params.items()]
    return f"{NK_SEARCH_URL}?ServiceKey={_SEARCH_KEY_ENC}&{'&'.join(parts)}"


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _dedup(items: list[dict], key: str) -> list[dict]:
    seen: set[str] = set()
    result = []
    for item in items:
        val = item.get(key, "")
        if val not in seen:
            seen.add(val)
            result.append(item)
    return result


def _has_exact_match(api_result: dict, term: str) -> bool:
    """용어사전 결과 중 검색어와 정확히 일치하는 용어명 존재 여부"""
    return any(item.get("용어명", "") == term for item in (api_result.get("items") or []))


# ── API 호출 (실제 사용: 2개) ─────────────────────────────────────────────────

def fetch_nk_dictionary(term: str) -> dict[str, Any]:
    """북한 용어사전 API — 179,085건, 정확 일치 검색"""
    url = _build_url_dict(NK_DICTIONARY_URL, keyword=term, type="json", pageNo=1, numOfRows=MAX_RESULTS * 3)
    try:
        resp = http_requests.get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        if data.get("resultCode") != "0":
            return {"error": f"API 오류: {data.get('resultMsg', '알 수 없음')}"}
        items = _dedup(data.get("items") or [], key="descript")[:MAX_RESULTS]
        return {
            "total": data.get("totalCount", 0),
            "items": [
                {
                    "용어명": item.get("word", "").strip(),
                    "카테고리": item.get("catgory", "").strip(),
                    "정의": _strip_html(item.get("descript", "")),
                }
                for item in items
            ],
        }
    except http_requests.exceptions.Timeout:
        return {"error": "타임아웃"}
    except Exception as e:
        return {"error": f"호출 실패: {e}"}


def fetch_lang_compare(term: str) -> dict[str, Any]:
    """남북한 언어비교 API — 22,192건, 남한 대응어 검색"""
    url = _build_url_dict(NK_LANG_COMPARE_URL, keyword=term, type="json", pageNo=1, numOfRows=MAX_RESULTS)
    try:
        resp = http_requests.get(url, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        if data.get("resultCode") != "0":
            return {"error": f"API 오류: {data.get('resultMsg', '알 수 없음')}"}
        items = data.get("items") or []
        return {
            "total": data.get("totalCount", 0),
            "items": [
                {"남한어": i.get("koword", "").strip(), "북한어": i.get("nkword", "").strip()}
                for i in items
            ],
        }
    except http_requests.exceptions.Timeout:
        return {"error": "타임아웃"}
    except Exception as e:
        return {"error": f"호출 실패: {e}"}


# ── 통합검색 API (보관용 — 기본 흐름에서 호출 안 됨) ───────────────────────────
# 제외 이유: 데이터량 10건(1990년대 자료 위주)으로 확인, 검색 성공률 사실상 0%
# 재활용 시: handle_call_tool에서 fetch_integrated_search(term) 호출하면 됨

def fetch_integrated_search(term: str) -> dict[str, Any]:
    """
    북한정보포털 통합검색 API (보관용)

    필수: cl(동향|개황) + thema(1~5) + pageNo + numOfRows
    옵션: keyword (한글 raw 삽입 — percent-encode 시 rc=11)
    주의: type=json 미지원, ServiceKey(대문자) 사용
    """
    all_items: list[dict] = []
    total_sum = 0

    for cl_val, thema_val in _SEARCH_CL_THEMA:
        url = _build_url_search(cl=cl_val, thema=thema_val, keyword=term, pageNo=1, numOfRows=MAX_RESULTS)
        try:
            resp = http_requests.get(url, timeout=TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            rc = str(data.get("resultCode", ""))
            if rc == "0":
                items_raw = data.get("items") or []
                total_sum += int(data.get("totalCount") or 0)
                for item in items_raw[:MAX_RESULTS]:
                    all_items.append({
                        "분류": item.get("cl", cl_val),
                        "주제": item.get("thema", thema_val),
                        "제목": _strip_html(item.get("sj", "")),
                        "내용": _strip_html(item.get("cn", "")),
                        "url": item.get("url", ""),
                    })
            elif rc == "11":
                return {"unavailable": True, "error": "rc=11: cl+thema 포함해도 오류"}
            else:
                return {"error": f"API 오류 rc={rc}: {data.get('resultMsg', '')}"}
        except http_requests.exceptions.Timeout:
            return {"error": "타임아웃"}
        except Exception as e:
            return {"error": f"호출 실패: {e}"}
        if len(all_items) >= MAX_RESULTS * 2:
            break

    return {"total": total_sum, "items": all_items[:MAX_RESULTS * 2]}


# ── 결과 포맷 ────────────────────────────────────────────────────────────────

def format_result(term: str, dict_result: dict, compare_result: dict) -> str:
    lines: list[str] = []

    # ── [용어사전] ──
    if "error" in dict_result:
        lines.append(f"[용어사전] 확인 실패: {dict_result['error']}")
    elif not _has_exact_match(dict_result, term):
        partial = [i["용어명"] for i in (dict_result.get("items") or [])]
        if partial:
            lines.append(f"[용어사전] '{term}' 정확 일치 항목 없음 (부분 매칭: {', '.join(partial[:3])} 등)")
        else:
            lines.append(f"[용어사전] '{term}' 검색 결과 없음")
        lines.append("")
        lines.append("확인 실패 — 통일부 데이터베이스에서 찾을 수 없음")
        lines.append("(Claude 자체 지식으로 보충하지 않음)")
    else:
        total = dict_result["total"]
        lines.append(f"[용어사전] 총 {total}건 중 상위 {len(dict_result['items'])}건\n")
        for i, item in enumerate(dict_result["items"], 1):
            lines.append(f"  [{i}] 용어명: {item['용어명']}")
            lines.append(f"      카테고리: {item['카테고리']}")
            descript = item["정의"]
            if len(descript) > 500:
                descript = descript[:500] + "…"
            lines.append(f"      정의: {descript}")
            lines.append(f"      출처: 통일부 북한정보포털 용어사전")
            lines.append("")

    # ── [남북한 언어비교] ──
    lines.append("")
    if "error" in compare_result:
        lines.append(f"[남북한 언어비교] 확인 실패: {compare_result['error']}")
    elif not compare_result.get("items"):
        lines.append("[남북한 언어비교] 대응 표현 없음")
    else:
        lines.append("[남북한 언어비교]")
        for item in compare_result["items"]:
            lines.append(f"  남한어: {item['남한어']}  →  북한어: {item['북한어']}")

    return "\n".join(lines)


# ── MCP 서버 ─────────────────────────────────────────────────────────────────

server = Server("nk-term-checker")

TOOL_DEF = types.Tool(
    name="check_nk_term",
    description=(
        "통일부 오픈API로 북한 용어를 검색합니다. "
        "북한 용어사전(179,085건)과 남북한 언어비교(22,192건)를 조회하며, "
        "출처를 명확히 구분해 반환합니다. "
        "데이터베이스에서 찾지 못하면 '확인 실패'로만 답하고 추측하지 않습니다."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "term": {
                "type": "string",
                "description": "검색할 북한 용어 (예: 돈주, 장마당, 인민반)",
            }
        },
        "required": ["term"],
    },
)


async def handle_list_tools(ctx: Any, req: types.PaginatedRequestParams) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[TOOL_DEF])


async def handle_call_tool(ctx: Any, req: types.CallToolRequestParams) -> types.CallToolResult:
    if req.name != "check_nk_term":
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=f"알 수 없는 도구: {req.name}")],
            is_error=True,
        )

    args = req.arguments or {}
    term = str(args.get("term", "")).strip()
    if not term:
        return types.CallToolResult(
            content=[types.TextContent(type="text", text="term 파라미터가 필요합니다.")],
            is_error=True,
        )

    loop = asyncio.get_event_loop()

    # 용어사전 + 언어비교 병렬 호출
    dict_result, compare_result = await asyncio.gather(
        loop.run_in_executor(None, fetch_nk_dictionary, term),
        loop.run_in_executor(None, fetch_lang_compare, term),
    )

    text = format_result(term, dict_result, compare_result)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
        is_error=False,
    )


server.add_request_handler("tools/list", types.PaginatedRequestParams, handle_list_tools)
server.add_request_handler("tools/call", types.CallToolRequestParams, handle_call_tool)


async def main():
    async with stdio_server() as (read_stream, write_stream):
        init_options = server.create_initialization_options(
            notification_options=NotificationOptions(),
        )
        await server.run(read_stream, write_stream, init_options)


if __name__ == "__main__":
    asyncio.run(main())
