# NK Term Checker

An MCP (Model Context Protocol) server that connects Claude to South Korea's Ministry of Unification open data, so you can look up North Korea–related terms, organizations, and policy names directly inside Claude — with an official government source attached to every answer.

[한국어 설명은 아래를 참고하세요 ↓](#nk-term-checker-한국어)

---

## Why this exists

Looking up North Korean political/institutional terms usually means Googling and hoping the result is accurate — with no clear source to cite. This tool queries South Korea's official public data API directly, so answers come with a verifiable government source instead of a guess.

## What it does

- Exposes a single MCP tool, `check_nk_term`, that Claude can call automatically when you ask about a North Korea–related term
- Queries two official datasets in parallel:
  - **North Korean Terminology Dictionary** (179,085 entries) — political, economic, and institutional terms
  - **North–South Korean Language Comparison** (22,192 entries) — equivalent South Korean expressions, where available
- Returns the term, category, definition, and source — or clearly says **"not found"** if the term isn't in the dataset. It never fills the gap with a guess.

## Design principle

**If the data isn't there, say so.** This tool does not fall back on the AI's general knowledge to answer. A confident-sounding but unverified answer is worse than an honest "not found" — especially when the result may be quoted in research, reporting, or official use.

## What it's good at (and not)

Tested against 12 political/institutional terms:

| Result | Examples | Pattern |
|---|---|---|
| ✅ Found | Central Military Commission of the Workers' Party, General Secretary, Byungjin Line, Special Economic Zone | Official organization names, titles, and named policies |
| ⚠️ Found via retry | State Security Department | The term had been renamed (now "State Security Ministry") — the tool surfaced the naming history |
| ❌ Not found | Supreme People's Assembly, Juche Ideology, Tactical Nuclear Weapons | Concepts too basic to have a dictionary entry, or too recent to be indexed yet |

In short: strong on formal institutional and policy terminology, weaker on well-known everyday concepts or very recent terms.

## Setup

### 1. Get API keys (free, ~5 minutes)
Register at [data.go.kr](https://www.data.go.kr) and apply for:
- "통일부_북한 용어사전 조회 서비스" (Ministry of Unification — NK Terminology Dictionary)
- "통일부_남북한 언어비교 조회 서비스" (Ministry of Unification — Language Comparison)

Both are auto-approved. You'll get a service key immediately.

### 2. Set environment variables
```bash
cp .env.example .env
# then edit .env and add your keys
```

### 3. Register with Claude Desktop
Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "nk-term-checker": {
      "command": "python3",
      "args": ["/absolute/path/to/nk_term_mcp_server.py"],
      "env": {
        "NK_API_KEY": "your_dictionary_key",
        "NK_LANG_KEY": "your_language_comparison_key"
      }
    }
  }
}
```
Restart Claude Desktop.

### 4. Try it
Ask Claude: *"Check the North Korean term '돈주' (donju)"*

## Limitations

- Personal-use scale: each user needs their own free API key (data.go.kr limits ~10,000 calls/day per key)
- Coverage gaps for everyday slang and very recent terminology
- Currently Korean-language input/output only — an English-input wrapper is a planned improvement

## License
MIT — use, fork, and adapt freely. Bring your own data.go.kr API key.

---

# NK Term Checker (한국어)

Claude를 대한민국 통일부 공공데이터와 연결해주는 MCP(Model Context Protocol) 서버입니다. 북한 관련 용어·기구명·정책명을 Claude 안에서 바로 확인할 수 있고, 모든 답변에 정부 공식 출처가 함께 붙습니다.

## 왜 만들었나

북한 관련 정치·행정 용어를 확인하려면 보통 검색에 의존하게 되는데, 출처가 불명확하고 정확도를 확신하기 어렵습니다. 이 도구는 통일부 공식 공공데이터 API를 직접 조회해서, 추측이 아니라 검증 가능한 정부 출처가 붙은 답을 줍니다.

## 하는 일

- Claude가 북한 관련 용어를 물으면 자동으로 호출하는 도구(`check_nk_term`) 1개 제공
- 아래 두 공식 데이터셋을 병렬로 조회:
  - **북한 용어사전** (179,085건) — 정치·경제·기구 관련 용어
  - **남북한 언어비교** (22,192건) — 대응하는 남한 표현(있는 경우)
- 용어명·카테고리·정의·출처를 반환하거나, 데이터에 없으면 **"확인 실패"**로 명확히 답합니다. 없는 걸 지어내지 않습니다.

## 설계 원칙

**데이터가 없으면 없다고 말합니다.** 이 도구는 AI의 일반 지식으로 빈틈을 채우지 않습니다. 그럴듯하지만 검증 안 된 답변은, 특히 연구·보도·공식 업무에 인용될 수 있는 상황에서는 정직한 "확인 실패"보다 위험합니다.

## 강점과 한계

정치·기구 용어 12개로 테스트한 결과:

| 결과 | 예시 | 패턴 |
|---|---|---|
| ✅ 성공 | 당 중앙군사위원회, 총비서, 병진노선, 특수경제지대 | 공식 기구명·직책·정책 명칭 |
| ⚠️ 재검색으로 성공 | 국가안전보위성 | 명칭이 바뀌어(현재는 "국가보위성") 있었고, 이 이력을 확인해줌 |
| ❌ 실패 | 최고인민회의, 주체사상, 전술핵무기 | 너무 기본적인 개념이거나, 아직 등재 안 된 최신 용어 |

정리하면: 공식 기구·정책 용어에는 강하고, 이미 잘 알려진 상식 개념이나 최신 용어는 약합니다.

## 설치 방법

### 1. API 키 발급 (무료, 약 5분)
[data.go.kr](https://www.data.go.kr) 가입 후 아래 두 개 활용신청:
- "통일부_북한 용어사전 조회 서비스"
- "통일부_남북한 언어비교 조회 서비스"

둘 다 자동승인이라 즉시 서비스키 발급됩니다.

### 2. 환경변수 설정
```bash
cp .env.example .env
# .env 파일 열어서 발급받은 키 입력
```

### 3. Claude Desktop 등록
`~/Library/Application Support/Claude/claude_desktop_config.json`에 추가:
```json
{
  "mcpServers": {
    "nk-term-checker": {
      "command": "python3",
      "args": ["/절대경로/nk_term_mcp_server.py"],
      "env": {
        "NK_API_KEY": "발급받은_용어사전_키",
        "NK_LANG_KEY": "발급받은_언어비교_키"
      }
    }
  }
}
```
Claude Desktop 재시작.

### 4. 테스트
Claude에게 물어보세요: *"북한 용어 '돈주' 확인해줘"*

## 한계
- 개인 사용 규모 기준 — 각자 본인 API 키 발급 필요 (data.go.kr 1인당 일 10,000건 한도)
- 신조어·최신 유행어는 커버 범위 밖
- 현재는 한국어 입출력만 지원 — 영어 입력 지원은 다음 개선 과제

## 라이선스
MIT — 자유롭게 사용·포크·수정 가능. 본인의 data.go.kr API 키만 있으면 됩니다.
