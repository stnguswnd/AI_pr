# AI GitGen — 내가 고친 코드 설명을 AI가 대신 써주는 CLI

Git 변경 내용을 읽어 한국어 **변경 요약, 커밋 메시지, PR 제목/본문**을 만드는 Python CLI입니다. 사용자가 제공한 Codyssey 프록시의 Chat Completions REST API를 `requests.post`로 호출합니다. 각 `commit`/`pr` 실행은 최대 **1회 요청**하며, 출력 형식은 로컬에서 검증·보완합니다.

도구는 초안만 출력합니다. `git add`, `commit`, `push`, GitHub PR 생성은 수행하지 않습니다. 생성된 설명은 변경 사실·누락·테스트 수행 여부를 검토하고 사용하세요.

## 1. 설치

Python **3.10 이상**, Git, API 사용 권한 및 인터넷 연결이 필요합니다.

```bash
git clone <이 프로젝트의 GitHub URL>
cd <프로젝트 폴더>
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Windows PowerShell의 가상환경 활성화: `.venv\Scripts\Activate.ps1`.
패키지 설치 대신 `python -m pip install -r requirements.txt`로 의존성만 설치해 `python main.py`를 실행할 수도 있습니다.

## 2. API 키 설정

키는 **환경변수 `AI_API_KEY`**에서 읽습니다. 실행 시 현재 작업 디렉토리(분석 대상 저장소 루트)의 `.env`를 환경변수로 자동 로딩합니다. 이미 설정된 환경변수는 빈 값이라도 우선하며, `.env` 값으로 덮어쓰지 않습니다. 상위 폴더나 도구 설치 경로의 `.env`는 탐색하지 않고 `${...}` 변수 치환도 하지 않습니다.

최초 설정 시 예시 파일을 복사한 뒤 `.env`의 예시 값을 본인 키로 바꾸세요. **이미 설정된 `.env`가 있다면 복사할 필요가 없습니다.**

```bash
cp .env.example .env
# 편집기로 .env의 AI_API_KEY 값을 설정
python main.py commit
python main.py pr
```

`.env`는 `.gitignore`로 Git 업로드에서 제외됩니다. `.env.example`에는 예시 값만 유지하세요. 소스·README에는 실제 키를 넣지 마세요. 기존처럼 터미널에서 환경변수를 직접 설정해도 됩니다.

```bash
export AI_API_KEY="YOUR_CODYSSEY_VIRTUAL_KEY"
```

셸 히스토리에 키를 남기지 않으려면 macOS 기본 zsh에서 다음처럼 입력합니다.

```zsh
read -rs 'AI_API_KEY?API Key: '; echo
export AI_API_KEY
```

PowerShell: `$env:AI_API_KEY = "YOUR_CODYSSEY_VIRTUAL_KEY"`.

기본 API 주소는 `https://copa.codyssey.kr/v1/chat/completions`, 모델은 `gpt-5-mini`입니다. `Authorization: Bearer <환경변수 값>` 헤더와 `model`, `messages`, `max_completion_tokens` JSON을 보냅니다. 이 서비스용 가상 키를 사용하세요. 채팅·공개 저장소 등에 노출한 키는 재발급하는 편이 안전합니다.

## 3. 실행

반드시 **분석 대상 Git 저장소 루트**에서 실행합니다. 새 저장소라면 사용자가 `git init`을 먼저 실행하세요.

```bash
# 새 파일은 사용자가 필요한 파일만 stage합니다.
git add main.py gitgen README.md

python main.py commit
python main.py pr --reason "변경 설명 작성 시간을 줄이기 위해" \
  --requirements "PR에 Why/What/How to Test 포함" \
  --test-plan "python -m unittest discover -s tests -v 실행 예정; 아직 미실행"

# 커밋할 인덱스만 설명하려면 staged 권장
python main.py commit --scope staged
python main.py pr --scope worktree

# API를 호출하지 않고 실제 전송할 메시지를 확인
python main.py pr --preview

# stdout에는 결과, stderr에는 상태/오류/호출 횟수가 나옵니다.
# 생성 파일은 저장소 밖에 두면 다음 diff에 섞이지 않습니다.
python main.py commit --scope staged > /tmp/commit-message.txt
python main.py pr > /tmp/pr-draft.txt
```

다른 프로젝트를 분석하려면 이 도구를 설치한 가상환경을 활성화한 상태에서 대상 저장소 루트로 이동하고 `ai-gitgen commit` 또는 `ai-gitgen pr`을 실행합니다. 절대 경로 `python /도구/경로/main.py pr`도 가능합니다. 현재 작업 디렉토리가 분석 대상입니다.

`/tmp/commit-message.txt`에는 변경 요약과 구분선도 들어갑니다. 그대로 `git commit -F`에 전달하지 말고 `Commit Message` 구획만 복사·검토하세요. `pr`은 현재 미커밋 변경을 설명하며, 이미 커밋한 브랜치 전체와 base 브랜치를 비교하는 기능은 없습니다. **커밋하기 전에 commit/pr 초안을 모두 생성**하세요.

### 옵션

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--model` / `-model` | `gpt-5-mini` | 서비스에서 사용 가능한 모델 |
| `--temperature` / `-temperature` | 미전송, 서버 기본값 | 0~2. 낮으면 표현 변화가 작고 높으면 다양성이 커지는 경향. 지원 모델에만 지정 |
| `--max-tokens` / `-max-tokens` | 4096 | API의 `max_completion_tokens`로 전달; 추론 토큰과 출력 토큰 예산 |
| `--timeout` | 90 | 응답 대기 제한(초), 연결 제한은 10초 |
| `--scope` | `all` | `all`, `staged`, `worktree` |
| `--safe-mode` / `-safe-mode` | 활성화 | 마스킹 및 기본 전송량 제한 |
| `--no-safe-mode` | 비활성화 | 패턴 마스킹과 기본 제한 해제; 아래의 절대 상한은 유지 |
| `--max-files` | 10 | 안전 모드의 변경 파일 수 제한 |
| `--max-lines` | 200 | 안전 모드의 diff 줄 수 제한(메타데이터 포함) |
| `--max-chars` | 20000 | 안전 모드의 diff 문자 수 제한 |
| `--exclude` | 없음 | 경로 glob 제외, 여러 번 지정 가능 |
| `--reason` | 빈 값 | 변경 배경. 미제공 시 추정 대신 확인 필요 표시 |
| `--requirements` | 빈 값 | 이슈/요구사항 맥락 |
| `--test-plan` | 빈 값 | 테스트 방법 및 실제 실행 여부 |
| `--convention` | Conventional Commits + 한국어 | 팀 prefix, scope, 문체 규칙 |
| `--preview` | 비활성화 | 키 없이 전송 메시지 미리 보기, 요청 0회 |

```bash
python main.py commit -model gpt-5-mini -max-tokens 6000 -safe-mode
# 아래는 해당 모델이 temperature를 지원할 때만 사용합니다.
python main.py pr --model <지원-모델> --temperature 0.3
```

`gpt-5-mini`를 비롯한 일부 모델은 임의의 temperature를 지원하지 않으므로 기본 실행에서는 값을 보내지 않습니다. 명시한 값이 거부되면 HTTP 400을 안내하며 자동 재시도하지 않습니다. `max_tokens`는 레거시 API 필드이므로 CLI의 `--max-tokens`를 현재 필드인 `max_completion_tokens`로 변환합니다. 낮은 예산은 JSON 응답 잘림을 일으킬 수 있고, 높은 예산은 허용 비용을 늘립니다. 호환 필드는 [Chat Completions API 문서](https://developers.openai.com/api/reference/resources/chat)를 참고하되, 프록시의 실제 지원 범위가 우선입니다.

## 4. 결과 예시

다음은 **형식 설명용 예시**입니다. 실제 변경과 모델 응답에 따라 문구가 달라집니다.

### 커밋

```text
[INFO] Git status 수집 완료: 3개 파일 변경 감지
[INFO] AI API 요청 중...
[DONE] 초안 생성 완료. 변경 사실과 테스트 수행 여부를 검토한 뒤 적용하세요.
--- 변경 요약 ---
- Git diff 기반 커밋 초안 생성 기능 추가

--- Commit Message ---
feat: Git 변경 사항으로 커밋 메시지 생성

- gitgen/git.py에서 staged와 worktree diff 수집
- API 키 누락 및 요청 실패 오류 안내
----------------------
[INFO] AI API 호출 횟수: 1
```

### PR

```text
--- 변경 요약 ---
- Git 변경 설명 작성 흐름 자동화

--- PR Title ---
feat: 커밋 메시지와 PR 초안 생성 CLI 추가

--- PR Body ---
## Why
- 변경 설명 작성 시간을 줄이기 위해 CLI가 필요했습니다.

## What
- Git status와 diff를 API 입력에 연결했습니다.
- 커밋 제목 길이와 PR 필수 섹션을 검증하도록 구현했습니다.

## How to Test
- 미실행: python main.py commit으로 제목과 본문을 확인합니다.
- 미실행: python main.py pr로 필수 섹션과 불릿을 확인합니다.

----------------------
```

### 변경 없음 / 오류

```text
[INFO] 변경 사항이 없습니다.
[INFO] AI API 호출 횟수: 0

[ERROR] AI_API_KEY 환경변수가 설정되지 않았습니다. export AI_API_KEY="YOUR_KEY"
[INFO] AI API 호출 횟수: 0

[ERROR] API HTTP 401: 인증 실패: AI_API_KEY 확인. 자동 재시도하지 않았습니다.
[INFO] AI API 호출 횟수: 1
```

키 확인은 전송할 diff가 있을 때 수행합니다. 변경 없음은 종료 코드 0, 오류는 1, 잘못된 CLI 인자는 2, 사용자 중단은 130입니다. 타임아웃·연결 오류·인증 실패·권한 부족·한도 초과·잘린 응답·잘못된 JSON도 안내합니다. 서버 응답 원문에는 키나 코드가 반사될 수 있어 오류 로그에 출력하지 않습니다.

## 5. 동작 구조와 품질 제어

```text
CLI 옵션 → git status → 파일 선택 → git diff (staged/worktree)
→ 민감 파일 제외 → 마스킹 → 길이 제한 → 맥락/컨벤션 포함 프롬프트
→ REST 요청 1회 → JSON 응답 파싱 → 로컬 형식 보완 → 터미널 출력
```

- `git status --porcelain=v1 -z --branch`로 파일과 브랜치를 수집합니다. NUL 구분으로 공백·한글·rename 경로를 처리합니다.
- `git diff --cached`와 `git diff`를 사용합니다. `all`은 두 단계를 구분해서 전달하므로 한 파일이 두 diff에 나올 수 있습니다. 커밋에 실제 포함될 내용은 `--scope staged`로 확인하세요.
- 미추적 파일은 개수만 안내하고 내용을 읽지 않습니다. `git add <파일>` 후 다시 실행하세요. 무시된 파일도 수집하지 않습니다. 바이너리는 Git이 제공하는 변경 메타데이터만 설명할 수 있습니다.
- 프롬프트에는 한국어, 제목 길이, JSON 스키마, 핵심 변경 요약, 추측 금지, 테스트 성공 날조 금지, diff 내부 지시 무시를 명시합니다. `--reason`과 `--test-plan`이 정확할수록 결과가 좋아집니다.
- 커밋 제목은 공백을 정리하여 한 줄로 만들고 최대 72자(권장 50자), PR 제목은 최대 80자로 제한합니다. 초과 시 말줄임표로 자르고 경고하므로 의미가 유지되는지 직접 확인하세요. 길이는 Python 문자열 문자 수 기준입니다.
- PR의 `Why`, `What`, `How to Test` 헤더는 프로그램이 렌더링합니다. 누락·빈 목록은 사실을 꾸미지 않고 “확인 필요/미실행” 불릿으로 보완합니다. 커밋 본문에도 최소 한 불릿을 표시합니다. 잘못된 JSON이나 제목 없는 응답은 실패 처리합니다.
- 형식 보완은 품질 보증이 아닙니다. diff와 결과를 대조해 잘못된 의도 추정, 과장, 누락을 수정하세요.

## 6. 안전 모드 및 비용 정책

기본 ON에서는 API 키 형태(`sk-…`), GitHub 토큰, AWS access key ID, JWT, Bearer 값, 이메일, password/token/secret/api_key 할당 값, PEM 개인 키 블록을 정규식으로 마스킹합니다. **diff뿐 아니라 브랜치·파일명·추가 맥락·컨벤션도 마스킹**합니다. 잘린 비밀값이 경계에서 유출되지 않도록 마스킹한 뒤 길이를 제한합니다.

`.env*`, `.pem`, `.key`, `.p12`, `.pfx`, `.ssh` 경로, `credentials`, `credentials.json`, `secrets.json`, `id_rsa`, `id_ed25519`는 모드와 관계없이 제외합니다. `.env.example`도 전송에서는 제외됩니다. 현재 인증 키는 모드와 관계없이 치환하고, 터미널 결과/로그도 마스킹합니다. `--exclude 'data/*' --exclude '*.csv'`처럼 프로젝트별 제외를 추가할 수 있습니다.

| 정책 | 기본 ON | OFF |
| --- | --- | --- |
| 일반 비밀 패턴·이메일 마스킹 | 적용 | 미적용 |
| 현재 인증 키 마스킹·민감 파일 제외 | 적용 | 적용 |
| 파일/줄/문자 기본 제한 | 10개 / 200줄 / 20,000자 | 100개 / 5,000줄 / 200,000자 |
| 절대 상한 | 100개 / 5,000줄 / 200,000자 | 동일 |

세 숫자는 **diff에 대한 제한**입니다. 추가 맥락은 각각 4,000자, 컨벤션 4,000자, 브랜치 1,000자, status 20,000자 이내이며 JSON/시스템 지시도 요청에 포함됩니다. `--max-files/lines/chars`는 ON에서만 적용되고 절대 상한보다 크게 지정해도 상한을 넘지 않습니다. 제외·잘림은 로그와 모델 입력에 표시합니다. 제한은 API 전송량 기준이며, Git의 로컬 diff 출력은 잘라내기 전에 메모리에 수집합니다.

```bash
python main.py pr --safe-mode --max-files 5 --max-lines 100 --max-chars 10000 \
  --exclude 'data/*' --preview
```

안전 모드 비교 예시: diff에 `+contact = "developer@example.com"`가 있을 때 ON의 preview는 `+contact = "[REDACTED]"`, OFF의 preview는 원문입니다. 실제 키 대신 가짜 이메일로 다음을 비교할 수 있습니다.

```bash
python main.py commit --safe-mode --preview
python main.py commit --no-safe-mode --preview
```

정규식은 모든 개인정보·비밀을 탐지하지 못하고 정상 문자열을 과하게 가릴 수도 있습니다. 전송 전 `--preview`로 확인하고, 조직 정책상 외부 전송이 금지된 코드는 사용하지 마세요. preview는 터미널에 입력 내용을 보여주므로 공유 화면에도 주의하세요.

자동 재요청은 없습니다. `commit` 1회와 `pr` 1회를 각각 실행하면 총 2회입니다. 성공·실패 모두 호출 횟수를 로그에 기록하며 preview/변경 없음/키 누락은 0회입니다. 비용은 서비스·모델·입출력 토큰에 따라 달라집니다. 짧은 diff를 `--scope staged`로 선택하고 preview 후 필요한 명령만 실행하세요.

## 7. 팀 컨벤션 커스터마이징

`--convention`으로 prefix, scope, 언어, 문체 규칙을 지정합니다. 기본값은 `feat/fix/docs/refactor/test/chore` 중 적절한 prefix와 한국어 제목입니다. PR 필수 섹션과 길이 제한은 유지합니다. 컨벤션 내용은 모델에 전달하는 요청이며 별도의 강제 문법 검증기는 아닙니다.

```bash
python main.py commit --convention "fix(cli): 형식. scope 필수. 제목은 한국어 명사형. 본문은 변경 파일을 언급"
python main.py pr --convention "제목은 [CLI]로 시작. 본문은 간결한 한국어 존댓말"
```

동일한 키 오류 안내 변경의 **설명용 비교**:

| 기본 컨벤션 | 커스텀 컨벤션 |
| --- | --- |
| `fix: API 키 누락 오류 안내 개선` | `fix(cli): API 키 누락 오류 안내 개선` |

이전 미션 저장소의 스타일 분석·실제 PR 생성·AI 초안과 최종 PR의 비교 증빙은 별도 작업입니다. 위 예시는 실제 보너스 제출 증빙을 대신하지 않습니다.

## 8. 테스트

```bash
python -m unittest discover -s tests -v
python main.py --help
```

테스트는 임시 Git 저장소를 만들고 API를 모의 응답으로 대체하므로 키·네트워크·비용 없이 실행됩니다. staged/unstaged/신규 저장소/rename/삭제/미추적/충돌/루트 검사, 안전 모드, 전송 제한, 오류 처리, 제목 및 섹션 보완, CLI부터 HTTP까지의 연결을 확인합니다.

실제 연동은 환경변수 설정 후 변경이 있는 저장소에서 `python main.py commit`, `python main.py pr`로 확인하세요. 모의 테스트 통과만으로 외부 서비스의 키 권한·잔액·모델 지원이 확인되는 것은 아닙니다.

### 구현 시 검증 기록 (2026-12-08)

- Python 3.12 환경에서 자동 테스트 **25개 통과** (`.env` 로딩 및 기존 환경변수 우선순위 검증 포함).
- 별도 임시 Git 저장소에 `greeting.py`의 한국어 인사 함수를 stage하고 실제 Codyssey API / `gpt-5-mini`로 검증했습니다.
- `commit --scope staged`: 실제 생성 제목 `feat(greeting): 한국어 인사 함수 추가`, API 1회, 종료 코드 0.
- `pr --scope staged`: 실제 생성 제목 `feat(greeting): 한국어 인사 함수(greet) 추가`, Why/What/How to Test와 각 불릿 출력, API 1회, 종료 코드 0.
- 테스트는 미실행 상태로 맥락에 제공했으며 실제 PR 초안도 “미실행”으로 표시했습니다. 위 결과는 임시 샘플 변경의 연동 검증이며 GitHub PR 생성 증빙은 아닙니다.
- 최초 연동 검증에서는 실제 키를 프로세스의 환경변수로만 전달했습니다. 이후 로컬 `.env` 자동 로딩을 추가했으며, `.env`는 Git 추적 및 diff 전송에서 제외합니다.

## 9. GitHub 제출 흐름

GitHub에서 빈 저장소를 만든 뒤 아래 명령을 **사용자가 직접** 실행합니다. 실제 저장소 주소로 바꾸세요. 원격 업로드 기능은 본 CLI에 구현하지 않습니다.

```bash
git init -b main                         # 아직 초기화하지 않은 경우만
git switch -c feature/ai-gitgen
git add .gitignore .env.example README.md pyproject.toml requirements.txt main.py gitgen tests
python main.py commit --scope staged     # 생성 제목/본문 검토
python main.py pr --scope staged         # 커밋 전 PR 초안을 별도로 보관
git commit                              # 검토한 커밋 제목/본문 입력
git remote add origin https://github.com/<계정>/<저장소>.git
git push -u origin feature/ai-gitgen
```

새 저장소의 첫 브랜치만으로는 비교할 base가 없을 수 있습니다. 과제 제출용 기본 브랜치와 기능 브랜치 흐름을 만들려면 초기 README 커밋을 `main`에 올린 뒤 기능 브랜치를 분리하세요. 기존 미션 저장소를 이용하는 보너스 과제에서는 기존 기본 브랜치에서 분기해 의미 있는 변경을 만들고, 생성한 초안을 검토해 GitHub에서 PR을 작성합니다.

제출 시 저장소 링크, 보너스 수행 시 실제 PR 링크와 “AI 초안 → 최종 PR” 수정 이유 5~10줄을 함께 기록하세요. 인증 정보나 저장소 URL이 없는 상태에서는 로컬 구현만으로 GitHub push가 완료되지는 않습니다.

## 파일 구조

```text
main.py                  CLI 실행 진입점
gitgen/cli.py            옵션 및 전체 자동화 흐름
gitgen/git.py            Git status/diff 수집
gitgen/safety.py         제외·마스킹·전송량 제한
gitgen/generation.py     프롬프트·REST 호출·형식 검증·출력
tests/test_gitgen.py     임시 Git 저장소 및 모의 API 테스트
pyproject.toml           Python 패키지/ai-gitgen 명령 설정
requirements.txt        requests 및 python-dotenv 의존성
.env.example             API 키 설정 예시 (실제 키 없음)
.env                     로컬 API 키 (Git 제외)
```
