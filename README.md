# PCB 업체 공시함

디스플레이 FPCB 조달용 글로벌 PCB 업체 정보 사이트 (GitHub Pages).

- `data/companies.json`: 업체 기본 정보
- `data/profiles/<업체 id>.json`: 업체별 상세 프로필 (매일 새벽 예약 작업 3개가 36곳 전부 갱신)
- 내 메모와 관심(★)은 비공개 저장소 `pcb-registry-notes`에 저장돼요 (토큰이 있는 기기에서만 보임)
- `data/news/feed.json`: 1시간마다 RSS로 모은 최근 7일 뉴스(제목·출처·날짜·링크·짧은 설명, 분류 cat, 보조 표시 tags: 거래량·특징주/신소재/신생·주목/공시). 증권 기사와 DART 주요 공시도 포함. 월별 보관은 `data/news/archive/`, 피드 상태는 `data/news/status.json`. 수집 목록은 `tools/news/feeds.json`, 실행은 `.github/workflows/news.yml`
- `index.html`: 사이트 화면 (챗봇 탭은 ⚙ 설정에 넣은 Anthropic API 키로 브라우저에서 Claude API를 직접 호출, 키는 각 기기 브라우저에만 저장)

메모는 비공개 저장소에 따로 저장돼서 이 공개 저장소에는 남지 않아요.
- `data/briefings.json`: 평일 08:20 업계 브리핑 모음 (날짜별, 예약 작업이 추가)
- `data/lessons.json`: 평일 07:13 PCB 쉬운 상식 모음 (번호별, 예약 작업이 추가)
