"""
통일부 오픈API 검색 스크립트
- 북한 용어사전 조회 서비스
- 남북한 언어비교 조회 서비스

사용법:
  python3 nk_term_check.py "확인하고 싶은 용어"
  python3 nk_term_check.py --test-search-api   ← 통합검색 API 연결 상태 점검

검증 완료 (2026-08-15):
- serviceKey: URL에 직접 삽입 (requests params 사용 시 이중인코딩 발생)
- 검색 파라미터: keyword (용어사전/언어비교 공통)
- 통합검색 API: percent-encoded 키, endpoint=search/getSearch
- API 1 응답 필드: catgory / word / descript (HTML)
- API 2 응답 필드: catgory / koword / nkword
"""

import os
import re
import sys
import urllib.parse

import requests

SERVICE_KEY = os.getenv("NK_API_KEY", "")
_SEARCH_KEY_RAW = os.getenv("NK_API_KEY_SEARCH", "")
_SEARCH_KEY_ENC = urllib.parse.quote(_SEARCH_KEY_RAW, safe="")

NK_DICTIONARY_URL  = "https://apis.data.go.kr/1250000/nkword/getNkword"
NK_LANG_COMPARE_URL = "https://apis.data.go.kr/1250000/nskwordcmp/getNskwordCmp"
NK_SEARCH_URL      = "https://apis.data.go.kr/1250000/search/getSearch"

# 통합검색 필수 파라미터 조합 (활용가이드 문서 확인)
# cl+thema 둘 다 필수, keyword는 옵션
# thema: 1:정치 2:경제 3:교육/문화 4:사회 5:군사
_SEARCH_CL_THEMA = [
    ("동향", "1"), ("동향", "2"), ("동향", "3"), ("동향", "4"), ("동향", "5"),
    ("개황", "1"), ("개황", "2"), ("개황", "3"), ("개황", "4"), ("개황", "5"),
]


def _build_url(base_url: str, **params) -> str:
    """serviceKey 이중인코딩 방지: key는 URL에 직접, 나머지는 urlencode"""
    query = urllib.parse.urlencode(params)
    return f"{base_url}?serviceKey={SERVICE_KEY}&{query}"


def _strip_html(text: str) -> str:
    """HTML 태그 제거 후 공백 정리"""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _dedup(items: list, key: str) -> list:
    """동일 항목 중복 제거"""
    seen = set()
    result = []
    for item in items:
        val = item.get(key, "")
        if val not in seen:
            seen.add(val)
            result.append(item)
    return result


def check_nk_term(term: str, num_rows: int = 5):
    """북한 용어사전에서 용어 검색 → 용어명 / 카테고리 / 정의 출력"""
    url = _build_url(NK_DICTIONARY_URL, keyword=term, type="json", pageNo=1, numOfRows=num_rows)
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    if data.get("resultCode") != "0":
        print(f"  API 오류: {data.get('resultMsg')}")
        return data

    items = _dedup(data.get("items") or [], key="descript")
    total = data.get("totalCount", 0)
    print(f"  검색 결과: {total}건 (상위 {len(items)}개 표시)\n")

    for i, item in enumerate(items, 1):
        word = item.get("word", "").strip()
        catgory = item.get("catgory", "").strip()
        descript = _strip_html(item.get("descript", ""))
        print(f"  [{i}] 용어명: {word}")
        print(f"      카테고리: {catgory}")
        print(f"      정의: {descript[:300]}{'...' if len(descript) > 300 else ''}")
        print()

    return data


def check_lang_compare(term: str, num_rows: int = 5):
    """남북한 언어비교 검색 → 남한어 / 북한어 / 카테고리 출력"""
    url = _build_url(NK_LANG_COMPARE_URL, keyword=term, type="json", pageNo=1, numOfRows=num_rows)
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    if data.get("resultCode") != "0":
        print(f"  API 오류: {data.get('resultMsg')}")
        return data

    items = data.get("items") or []
    total = data.get("totalCount", 0)
    print(f"  검색 결과: {total}건 (상위 {len(items)}개 표시)\n")

    if not items:
        print("  (해당 검색어에 대한 언어비교 데이터 없음)\n")
        return data

    for i, item in enumerate(items, 1):
        koword = item.get("koword", "").strip()
        nkword = item.get("nkword", "").strip()
        catgory = item.get("catgory", "").strip()
        print(f"  [{i}] 남한어: {koword}")
        print(f"      북한어: {nkword}")
        print(f"      카테고리: {catgory}")
        print()

    return data


def test_search_api():
    """
    통합검색 API 연결 상태 점검.
    사용: python3 nk_term_check.py --test-search-api

    점검 항목:
    1. 인증키 등록 여부 (403 = 미등록, 200 = 등록됨)
    2. rc=0 성공 여부 (rc=11 = 필수 파라미터 미확인 / API 미활성)
    3. 성공 시 응답 필드 목록 출력
    """
    print("=== 통합검색 API 연결 상태 점검 ===")
    print(f"Endpoint: {NK_SEARCH_URL}")

    # 키 등록 여부 먼저 확인
    probe_url = f"{NK_SEARCH_URL}?serviceKey={_SEARCH_KEY_ENC}&type=json&pageNo=1&numOfRows=1"
    try:
        r = requests.get(probe_url, timeout=15)
        print(f"HTTP 상태코드: {r.status_code}")
        if r.status_code == 403:
            print("결과: 키 미등록 (403) — data.go.kr에서 해당 API 승인 확인 필요")
            return
        if r.status_code != 200:
            print(f"결과: 예외 상태코드 {r.status_code}\n{r.text[:200]}")
            return
    except requests.exceptions.Timeout:
        print("결과: 타임아웃")
        return

    print("키 등록 상태: OK (200)")

    # cl+thema 필수 파라미터 포함해서 시도 (한글 raw 삽입)
    print("\n[필수 파라미터: cl, thema / 옵션: keyword]")
    thema_names = {"1":"정치","2":"경제","3":"교육/문화","4":"사회","5":"군사"}
    found = False
    for cl_val, thema_val in _SEARCH_CL_THEMA[:4]:  # 테스트는 일부만
        url = f"{NK_SEARCH_URL}?ServiceKey={_SEARCH_KEY_ENC}&cl={cl_val}&thema={thema_val}&keyword=장마당&pageNo=1&numOfRows=2"
        try:
            r = requests.get(url, timeout=15)
            data = r.json()
            rc = str(data.get("resultCode", ""))
            total = data.get("totalCount", 0)
            if rc == "0":
                items = data.get("items") or []
                status = f"✅ rc=0, 총 {total}건"
                if items and not found:
                    print(f"cl={cl_val} thema={thema_val}({thema_names[thema_val]}): {status}")
                    print(f"  응답 필드: {list(items[0].keys())}")
                    print(f"  첫 항목 제목: {items[0].get('sj', '')[:80]}")
                    found = True
                else:
                    print(f"cl={cl_val} thema={thema_val}({thema_names[thema_val]}): {status}")
            elif rc == "11":
                print(f"cl={cl_val} thema={thema_val}: rc=11 — 파라미터 오류")
            else:
                print(f"cl={cl_val} thema={thema_val}: rc={rc} — {data.get('resultMsg', '')}")
        except Exception as e:
            print(f"cl={cl_val} thema={thema_val}: 에러 — {e}")

    print("\n재시도: python3 nk_term_check.py --test-search-api")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python3 nk_term_check.py \"확인할 용어\"")
        print("       python3 nk_term_check.py --test-search-api")
        sys.exit(1)

    if sys.argv[1] == "--test-search-api":
        test_search_api()
        sys.exit(0)

    query = sys.argv[1]

    print(f"=== '{query}' 검색: 북한 용어사전 ===")
    check_nk_term(query)

    print(f"=== '{query}' 검색: 남북한 언어비교 ===")
    check_lang_compare(query)
