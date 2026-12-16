# 공시함 무료 챗봇 (NVIDIA + Cloudflare Worker)

공시함 사이트 챗봇이 NVIDIA 무료 API(Nemotron)로 답하도록 중계하는 Worker입니다.
NVIDIA API 키는 Worker의 비밀 변수에만 저장되고, 사이트와 GitHub 저장소에는 들어가지 않습니다.

```
공시함 사이트(github.io) ──질문+자료──▶ Cloudflare Worker ──키 붙여서──▶ NVIDIA API
                        ◀──답변(스트리밍)──                ◀──────────────
```

## 1. NVIDIA API 키 발급 (5분)
1. https://build.nvidia.com 접속 → 오른쪽 위 Login (NVIDIA 계정, 개인 메일로 가입)
2. 모델 페이지(예: nemotron-3.5-super-vl-120b-a12b)에서 **Get API Key** → **Generate Key**
3. `nvapi-`로 시작하는 키를 복사해 둡니다. (다시 볼 수 없으니 메모장에 잠시 보관)

## 2. Cloudflare Worker 만들기 (10분)
1. https://dash.cloudflare.com 가입/로그인 (무료 플랜)
2. 왼쪽 메뉴 **Compute (Workers)** → **Workers & Pages** → **Create** → **Create Worker**
3. 이름: `pcb-ai` → **Deploy**
4. **Edit code** → 기존 코드를 모두 지우고 이 폴더의 `worker.js` 내용을 붙여넣기 → **Deploy**
5. Worker 화면 → **Settings** → **Variables and Secrets** → **Add**
   - Type: **Secret**
   - Name: `NVIDIA_API_KEY`
   - Value: 1번에서 복사한 `nvapi-...` 키
   - **Deploy** (저장)
6. Worker 주소 확인: `https://pcb-ai.<내계정>.workers.dev`
   - 브라우저로 열었을 때 `{"ok":true,...}`가 보이면 정상

## 3. 사이트에 연결 (1분)
1. 공시함 사이트 → 오른쪽 위 **⚙ 설정**
2. **무료 챗봇 (NVIDIA)** → Worker 주소에 2-6의 주소 붙여넣기
3. 모델 선택 (기본: Nemotron 3.5 Super) → **저장**
4. **챗봇** 탭에서 질문
   - 노트북, 아이패드 각각 한 번씩 설정해야 합니다 (브라우저마다 저장).

## 모델
| 모델 | 특징 |
|---|---|
| Nemotron 3.5 Super (기본) | 균형. 대부분 질문에 추천 |
| Nemotron 3.5 Lightning | 가장 빠름. 간단한 질문 |
| Nemotron 3 Ultra | 가장 정확하지만 느림. 비교·분석 질문 |

## 주의
- NVIDIA 무료 API는 체험(Trial) 약관이 적용됩니다. 호출 한도나 제공 모델이 바뀔 수 있습니다.
- 공시함의 공개 정보만 보냅니다. **회사 수급·단가 등 사내 자료는 이 챗봇에 넣지 마세요.** (외부 서버로 전송됨)
- Worker는 `https://mingugim33.github.io`에서 온 요청만 받습니다. 사이트 주소가 바뀌면 `worker.js`의 `ALLOWED_ORIGINS`를 고치세요.
- 키가 유출됐다고 의심되면 build.nvidia.com에서 키를 삭제하고 새로 발급해 5번만 다시 하면 됩니다.

## 문제 해결
| 증상 | 확인할 것 |
|---|---|
| "Worker 주소가 맞는지 확인" | 주소 오타, `https://`로 시작하는지 |
| 403 | 사이트 주소가 ALLOWED_ORIGINS에 있는지 |
| 500 NVIDIA_API_KEY 없음 | 2-5 비밀 변수 이름이 정확히 `NVIDIA_API_KEY`인지 |
| 401 | NVIDIA 키가 맞는지, 만료되지 않았는지 |
| 429 | 무료 한도 초과, 잠시 후 다시 |
| 404 모델 | build.nvidia.com에서 모델 이름이 바뀌었는지 → worker.js `MODELS` 수정 |
