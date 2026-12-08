# AI GitGen — 내가 고친 코드 설명을 AI가 대신 써주는 CLI

Git 변경 내용을 읽어 한국어 **변경 요약, 커밋 메시지, PR 제목/본문**을 만드는 Python CLI입니다. 사용자가 제공한 Codyssey 프록시의 Chat Completions REST API를 `requests.post`로 호출합니다. 각 `commit`/`pr` 실행은 최대 **1회 요청**하며, 출력 형식은 로컬에서 검증·보완합니다.

도구는 초안만 출력합니다. `git add`, `commit`, `push`, GitHub PR 생성은 수행하지 않습니다. 생성된 설명은 변경 사실·누락·테스트 수행 여부를 검토하고 사용하세요.

**평가 시연은 아래 0절을 순서대로 실행하세요.** 설치가 처음이면 1~2절을 먼저 완료하세요. 설계 질문에 대한 짧은 답변도 0절에 포함했고, 상세 답변은 [REVIEW_QA.md](REVIEW_QA.md)에 정리했습니다.

<a id="evaluation-demo"></a>

## 0. 평가 시연: 준비부터 결과 확인까지

아래는 **macOS/Linux의 zsh 또는 bash에서 같은 터미널을 계속 사용**하는 절차입니다. Windows에서는 WSL 또는 Git Bash 환경에 맞게 Python 경로를 설정하세요. 이 프로젝트의 `.venv`에 설치를 완료하고 API 키를 설정한 상태에서 시작합니다. macOS의 `python3`가 3.10 미만이라면 설치 단계에서 `python3.12 -m venv .venv`처럼 3.10 이상 실행 파일을 지정하세요.

원본 저장소가 이미 커밋되어 있어도 시연할 수 있도록 별도의 임시 Git 저장소를 만듭니다. 원본 브랜치·파일·인덱스를 수정하지 않습니다. Git 수집은 임시 저장소 루트에서 수행하고 도구의 실행 파일은 절대 경로로 지정합니다.

| 순서 | 평가 항목 | 확인할 결과 | 실제 API 요청 |
| --- | --- | --- | --- |
| A | 환경 준비 | 임시 저장소 및 키 준비 | 0 |
| B | 변경 없음 | 안내 문구, 종료 코드 0 | 0 |
| C | 변경 준비·키 누락 | 키 오류, 종료 코드 1 | 0 |
| D | 커밋 생성 | 제목 한 줄과 핵심 변경 불릿 | 1 |
| E | PR 생성·형식 | 제목, 필수 세 섹션, 각 불릿 | 1 |
| F | 파라미터 비교 | 동일 입력의 4096/8192 토큰 결과 비교 | 추가 1 |
| G | 민감정보 대응 | 안전 모드 ON/OFF preview 차이 | 0 |

정상적으로 한 번씩 실행하면 **총 3회 요청**입니다. 각 CLI 실행은 최대 1회만 요청합니다. 실패한 단계를 다시 실행하면 요청 수가 늘어납니다. 아래 결과 파일에는 키를 기록하지 않으며, 임시 저장소의 `.env`는 Git에서 제외합니다.

### A. 시연 환경 준비

**이 프로젝트 루트**에서 아래 블록을 실행합니다. 새 터미널을 열었다면 A부터 다시 시작하세요. `.env`는 편집기로 설정하고 화면에 출력하지 마세요.

```bash
source .venv/bin/activate
export GITGEN_DEMO_ROOT="$PWD"
export GITGEN_DEMO_REPO="$(mktemp -d "${TMPDIR:-/tmp}/gitgen-demo.XXXXXX")"
export GITGEN_DEMO_OUT="$(mktemp -d "${TMPDIR:-/tmp}/gitgen-results.XXXXXX")"
git init -q "$GITGEN_DEMO_REPO"
python - <<'PY'
import os
from pathlib import Path
from dotenv import dotenv_values, set_key
root = Path(os.environ['GITGEN_DEMO_ROOT'])
repo = Path(os.environ['GITGEN_DEMO_REPO'])
key = os.environ.get('AI_API_KEY', dotenv_values(root / '.env', interpolate=False).get('AI_API_KEY', ''))
if not key or key == 'YOUR_CODYSSEY_VIRTUAL_KEY':
    raise SystemExit('먼저 실제 API 키를 설정하세요. 빈 AI_API_KEY 환경변수도 확인하세요.')
env = repo / '.env'
env.touch(mode=0o600)
set_key(str(env), 'AI_API_KEY', key)
with (repo / '.git/info/exclude').open('a') as f:
    f.write('\n.env\n__pycache__/\n*.pyc\n')
print('시연용 키 설정 완료 (값은 출력하지 않음)')
PY
```

위에서 오류가 없고 “시연용 키 설정 완료”가 출력된 경우에만 다음 블록으로 진행합니다.

```bash
gitgen_demo() {
  "$GITGEN_DEMO_ROOT/.venv/bin/python" "$GITGEN_DEMO_ROOT/main.py" "$@"
}
cd "$GITGEN_DEMO_REPO"
git status --short
```

`git status --short` 출력이 비어 있어야 합니다. 이후 명령의 `gitgen_demo`는 평가용 셸 함수이며, 앱의 별도 명령이나 API가 아닙니다.

### B. 변경 없음 시연

```bash
gitgen_demo commit
echo "종료 코드: $?"
```

기대 결과: `변경 사항이 없습니다`, `AI API 호출 횟수: 0`, `종료 코드: 0`. 아직 변경이 없으므로 API 키를 검사하거나 API를 호출하지 않습니다.

### C. 샘플 변경 생성과 키 누락 시연

다음 코드는 공백을 정리하고 빈 이름을 거부하는 한국어 인사 함수와 가짜 이메일 샘플을 만듭니다. `git add`까지 실행해야 실제 diff가 생깁니다.

```bash
cat > greeting.py <<'PY'
def greet(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("이름을 입력하세요")
    return f"안녕하세요, {cleaned}!"
PY
printf 'contact = "reviewer@example.com"\n' > sample.txt
git add greeting.py sample.txt
git diff --cached --stat
python - <<'PY'
from greeting import greet
assert greet('철수') == '안녕하세요, 철수!'
assert greet(' 영희 ') == '안녕하세요, 영희!'
try:
    greet('   ')
except ValueError:
    pass
else:
    raise AssertionError('빈 이름을 거부해야 합니다')
print('샘플 함수: 정상 이름/공백 정리/빈 이름 거부 3개 검사 통과')
PY
AI_API_KEY='' gitgen_demo commit --scope staged
echo "종료 코드: $?"
```

기대 결과: 함수 검사 3개 통과 후 키 미설정 오류, API 호출 0회, 종료 코드 1. `AI_API_KEY=''`는 이 명령에만 적용되어 `.env`를 수정하지 않습니다. 단순히 `unset`하면 `.env`에서 키가 다시 로딩되므로 빈 값으로 우선순위를 확인합니다.

### D. 실제 커밋 메시지 생성

먼저 전송 내용을 무료로 확인한 뒤 실제 API를 호출합니다.

```bash
gitgen_demo commit --scope staged --preview
gitgen_demo commit --scope staged \
  --reason "공백을 정리하고 빈 이름을 거부하는 인사 함수가 필요함" \
  --test-plan "정상 이름, 앞뒤 공백, 빈 이름 거부를 Python assert로 검사했고 3개 통과" \
  > "$GITGEN_DEMO_OUT/commit.txt" 2> "$GITGEN_DEMO_OUT/commit.log"
GITGEN_DEMO_RC=$?
cat "$GITGEN_DEMO_OUT/commit.log" "$GITGEN_DEMO_OUT/commit.txt"
echo "종료 코드: $GITGEN_DEMO_RC"
```

기대 결과: API 호출 1회, 종료 코드 0, 변경 요약과 `Commit Message` 구획. 제목은 한 줄·최대 72자이며 본문에 실제 핵심 변경이 있어야 합니다. 문구는 매 실행 달라집니다. 실패하면 로그의 원인을 해결한 후 해당 명령만 다시 실행하세요.

### E. 실제 PR 생성과 길이·구조 검사

아래의 `gitgen_pr_demo` 함수로 맥락을 고정합니다. 다음 F단계에서도 같은 함수를 사용하고 토큰 한도만 바꿉니다. 이 단계가 끝날 때까지 샘플 변경을 커밋하지 마세요.

```bash
gitgen_pr_demo() {
  gitgen_demo pr --scope staged --model gpt-5-mini \
    --reason "공백을 정리하고 빈 이름을 거부하는 인사 함수가 필요함" \
    --requirements "한국어 인사, 공백 제거, 빈 이름 ValueError" \
    --test-plan "정상 이름, 앞뒤 공백, 빈 이름 거부를 Python assert로 검사했고 3개 통과" \
    --max-tokens "$1"
}
gitgen_pr_demo 4096 > "$GITGEN_DEMO_OUT/pr-4096.txt" 2> "$GITGEN_DEMO_OUT/pr-4096.log"
GITGEN_DEMO_RC=$?
printf '%s\n' "$GITGEN_DEMO_RC" > "$GITGEN_DEMO_OUT/pr-4096.exit"
cat "$GITGEN_DEMO_OUT/pr-4096.log" "$GITGEN_DEMO_OUT/pr-4096.txt"
echo "종료 코드: $GITGEN_DEMO_RC"
```

종료 코드 0을 확인한 뒤 아래 검사로 **실제 생성된 최종 출력**을 확인합니다. D단계도 성공해야 합니다.

```bash
python - <<'PY'
import os
from pathlib import Path
out = Path(os.environ['GITGEN_DEMO_OUT'])
commit = (out / 'commit.txt').read_text()
pr = (out / 'pr-4096.txt').read_text()
def title(text, marker, maximum):
    value = text.split(marker + '\n', 1)[1].splitlines()[0]
    assert value.strip() and len(value) <= maximum, value
    print(f'{marker}: {len(value)}자 / 최대 {maximum}자')
title(commit, '--- Commit Message ---', 72)
title(pr, '--- PR Title ---', 80)
for header in ('Why', 'What', 'How to Test'):
    section = pr.split('## ' + header + '\n', 1)[1].split('\n## ', 1)[0]
    assert any(line.startswith('- ') and line[2:].strip() for line in section.splitlines()), header
    print(header + ': 불릿 확인')
assert any(line.startswith('- ') for line in commit.split('--- Commit Message ---', 1)[1].splitlines())
print('최종 출력 길이·필수 섹션·불릿 검사 통과')
PY
```

발표할 때는 “헤더와 불릿은 프로그램에서 적용하지만, 변경 사실과 테스트 결과의 정확성은 제가 diff와 대조합니다”라고 설명합니다. 제목 50자는 권장값이므로 51~72자는 경고 대상이지 최대 길이 위반은 아닙니다.

### F. max-tokens 변경 비교

E단계의 4096 결과를 재사용하고, **동일한 diff·모델·맥락**으로 8192 결과를 추가 생성합니다. 제목 길이 제한과 요구 섹션은 두 실행에서 동일합니다.

```bash
gitgen_pr_demo 8192 > "$GITGEN_DEMO_OUT/pr-8192.txt" 2> "$GITGEN_DEMO_OUT/pr-8192.log"
GITGEN_DEMO_RC=$?
printf '%s\n' "$GITGEN_DEMO_RC" > "$GITGEN_DEMO_OUT/pr-8192.exit"
cat "$GITGEN_DEMO_OUT/pr-8192.log" "$GITGEN_DEMO_OUT/pr-8192.txt"
echo "종료 코드: $GITGEN_DEMO_RC"
python - <<'PY'
import os
from pathlib import Path
out = Path(os.environ['GITGEN_DEMO_OUT'])
print('한도 | 종료 코드 | 출력 문자 수 | 불릿 수')
for limit in (4096, 8192):
    text = (out / f'pr-{limit}.txt').read_text()
    code = (out / f'pr-{limit}.exit').read_text().strip()
    bullets = sum(line.startswith('- ') for line in text.splitlines())
    print(f'{limit} | {code} | {len(text)} | {bullets}')
print('결과 보관 위치:', out)
PY
```

**판정과 설명:** 두 실행이 성공하면 출력 길이와 핵심 변경의 구체성을 대조합니다. 낮은 한도에서 “응답이 토큰 한도로 잘렸습니다” 오류가 나면 불완전한 결과를 출력하지 않은 것이며, 이를 “짧은 정상 결과”라고 설명하지 않습니다. 두 결과가 비슷하면 그 사실을 그대로 기록하세요.

`max-tokens`는 목표 글자 수가 아닌 추론·출력 예산의 상한이므로 값을 높여도 반드시 더 길고 상세해지지 않습니다. 이 시연은 **파라미터 변경과 그 결과를 비교하는 절차**이며, 성공한 두 초안의 길이 차이를 보장하지 않습니다. 평가자가 정상 결과끼리의 차이를 요구하면 두 실행 모두 성공하는 예산을 선택해 추가 실험하고 결과를 제출해야 합니다. 단일 비교로 확률적 모델의 일반적 경향을 입증할 수도 없습니다.

기본 모델에서는 임의의 temperature가 거부될 수 있어 이 시연은 평가 조건의 “temperature **또는** max-tokens” 중 후자를 사용합니다. temperature 실측 결과를 확보한 것으로 주장하지 않습니다.

### G. 안전 모드 ON/OFF 비교와 마무리

가짜 이메일이 있는 샘플의 preview만 비교하며 **추가 API 요청은 없습니다.**

```bash
gitgen_demo pr --scope staged --safe-mode --preview > "$GITGEN_DEMO_OUT/safe-on.json"
gitgen_demo pr --scope staged --no-safe-mode --preview > "$GITGEN_DEMO_OUT/safe-off.json"
python - <<'PY'
import os
from pathlib import Path
out = Path(os.environ['GITGEN_DEMO_OUT'])
on = (out / 'safe-on.json').read_text()
off = (out / 'safe-off.json').read_text()
assert 'reviewer@example.com' not in on and '[REDACTED]' in on
assert 'reviewer@example.com' in off
print('ON: 이메일 마스킹 확인 / OFF: 가짜 이메일 원문 확인 / API 요청 0회')
PY
cd "$GITGEN_DEMO_ROOT"
python -m unittest discover -s tests -v
git status --short
```

기대 결과: 안전 모드 차이 확인, 자동 테스트 25개 통과. 시작 전에 원본 저장소가 깨끗했다면 마지막 `git status --short`도 비어 있습니다. 임시 저장소와 결과는 터미널에 설정된 `GITGEN_DEMO_REPO`, `GITGEN_DEMO_OUT` 경로에 남습니다. 증빙을 보관한 후 아래 명령으로 **임시 저장소의 키 사본만** 제거하세요. 원본 `.env`와 결과 파일은 유지됩니다.

```bash
python - <<'PY'
import os
from pathlib import Path
(Path(os.environ['GITGEN_DEMO_REPO']) / '.env').unlink(missing_ok=True)
print('시연용 키 사본 제거 완료')
PY
```

### 설계·한계 질문에 대한 짧은 답변

| 평가 질문 | 답변 요지 |
| --- | --- |
| Git과 API 로직을 왜 분리했나? | `git.py`는 로컬 수집, `request_draft()`는 HTTP 통신을 담당합니다. 독립 수정과 모의 API 테스트가 쉬워집니다. |
| 프롬프트와 출력은 어떻게 분리했나? | 같은 모듈 안에서 `prompt()`는 지시·스키마, `normalize()`는 검증·보완, `render()`는 표시 형식을 담당합니다. |
| CLI 파라미터의 목적은? | 코드 수정 없이 조건을 바꿔 비교하고 명령으로 조건을 기록합니다. 조건 재현과 결과 문구의 동일성은 다릅니다. |
| 오류 처리는? | GitError/GenerationError를 CLI가 받아 stderr에 원인과 종료 코드를 표시합니다. 자동 재시도와 원문 오류 응답 출력은 하지 않습니다. |
| temperature의 영향은? | 지원 모델에서 낮으면 표현 변화가 작고 높으면 다양해지는 경향입니다. 사실성이나 길이를 보장하지 않습니다. |
| max_tokens의 영향·기준은? | 실제 필드는 `max_completion_tokens`, 기본 4096은 짧은 JSON을 완성할 여유를 둔 초기 예산입니다. 최적값으로 입증한 수치는 아닙니다. |
| 프롬프트에 무엇을 넣었나? | diff/status, scope, 변경 이유, 요구사항, 테스트 수행 여부, 컨벤션, 스키마, 길이 규칙, 누락·잘림 여부입니다. |
| 후처리를 선택한 이유는? | 형식은 로컬에서 검증해 요청을 1회로 유지합니다. 제목 절단이나 확인 필요 문구는 사용자 검토가 필요합니다. |
| AI 초안을 왜 검토하나? | 모델은 전체 배경·실행 결과를 알지 못하고 잘린 diff를 볼 수 있습니다. 변경 사실·의도·누락·테스트 결과를 대조해야 합니다. |
| 민감정보 대응은? | `.env` 제외, 추가·삭제 줄 모두 마스킹, 전송량 제한, 사용자 제외 패턴과 preview를 적용합니다. 정규식으로 모든 유출을 막지는 못합니다. |
| 팀 적용 시 첫 개선은? | 기본 브랜치와 현재 브랜치의 diff 수집입니다. 지금은 이미 커밋한 변경을 PR 입력으로 수집하지 못하므로 입력 범위 개선이 우선입니다. |

### 시연 중 막힐 때

| 증상 | 확인할 내용 |
| --- | --- |
| `gitgen_demo: command not found` | 같은 터미널인지 확인하고 A단계의 셸 함수를 다시 정의합니다. |
| 키를 설정했는데 키 누락 | C단계 외에도 셸의 `AI_API_KEY`가 빈 값이면 `.env`보다 우선합니다. 셸에서 `unset AI_API_KEY` 후 재시도합니다. |
| 변경 없음 또는 전송할 변경 없음 | C단계의 샘플 생성·`git add`가 실행됐는지 확인합니다. |
| HTTP 401/403/429 | 키 유효성·모델 권한·잔액/요청 한도를 확인합니다. |
| JSON 오류·토큰 잘림·타임아웃 | 로그 원인을 먼저 확인합니다. 예산/대기 시간을 바꿨다면 비교 조건에도 기록합니다. |
| 검사 코드에서 IndexError/AssertionError | 앞선 생성이 성공했는지, 결과 파일이 비지 않았는지 확인합니다. 형식 불일치는 성공으로 처리하지 않습니다. |

<a id="demo-verification"></a>

### 이 절차의 실제 실행 기록 (2026-12-08)

README의 실행 블록을 추출해 bash에서 시연했고, 정상 출력끼리 비교할 수 있도록 8192 예산 실행도 확인했습니다. 입력은 C단계의 두 파일, 모델은 `gpt-5-mini`, scope는 `staged`입니다. PR 비교에서는 diff와 변경 배경·요구사항·테스트 맥락을 동일하게 유지했습니다.

| 확인 항목 | 실제 결과 |
| --- | --- |
| 변경 없음 | 안내 출력, 종료 코드 0, API 0회 |
| 키 누락 | 오류 출력, 종료 코드 1, API 0회 |
| 샘플 함수 | 정상 이름·공백 정리·빈 이름 거부 3개 검사 통과 |
| 커밋 생성 | 제목 37자, 핵심 변경 불릿, 종료 코드 0, API 1회 |
| PR 4096 | 정상 생성, 제목 30자, 필수 3개 섹션과 불릿 확인, API 1회 |
| PR 8192 | 정상 생성, 필수 3개 섹션과 불릿 확인, API 1회 |
| 안전 모드 | ON 이메일 마스킹 / OFF 가짜 이메일 노출 확인, API 0회 |
| 자동 테스트 | 25개 통과 |

실제 PR 출력 전체(stdout, 구분선과 줄바꿈 포함)의 Python `len()` 기준 비교입니다. “불릿 수”에는 변경 요약의 불릿도 포함됩니다.

| max-tokens | 종료 코드 | 출력 문자 수 | 전체 불릿 수 | 관찰 |
| --- | --- | --- | --- | --- |
| 4096 | 0 | 593 | 8 | Why 2개, What 2개, How to Test 2개 불릿 |
| 8192 | 0 | 526 | 8 | Why 1개, What 2개, How to Test 3개 불릿 |
| 1024 (추가 한도 부족 실험) | 1 | 0 | 0 | 토큰 한도로 잘려 초안을 출력하지 않음 |

실제 생성 원문은 [커밋 초안](examples/evaluation/commit.txt), [PR 4096](examples/evaluation/pr-4096.txt), [PR 8192](examples/evaluation/pr-8192.txt)에 보관했습니다. **원문은 AI가 반환한 초안이며 검토 완료본이 아닙니다.** 일반 A~G 시연은 3회 요청이고, 위 1024 추가 실험까지 포함한 이번 검증은 총 4회 요청했습니다.

발표에서는 “예산 변경 시 결과가 달라지는 것은 관찰했지만, 예산을 늘려도 더 길어지지는 않았습니다. 이번에는 8192 결과가 더 짧고 테스트 절차는 세 불릿으로 나뉘었습니다. 단일 실행 결과라 이를 일반적인 인과관계로 단정하지 않습니다”라고 설명할 수 있습니다.

검토가 필요한 실제 사례도 있었습니다. C단계에서 검사를 통과했다고 알려줬지만 일부 초안은 “테스트 미실행”이라고 썼고, 전송 시 마스킹한 이메일을 소스에 저장된 플레이스홀더처럼 설명했습니다. 최종 적용 시 각각 **“로컬 assert 검사 3개 통과”**, **“가짜 연락처 예시 파일 추가”**로 고쳐야 합니다. 형식 검증 통과만으로 사실관계가 검증되는 것은 아닙니다.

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

현재 프로젝트처럼 구현과 문서가 이미 로컬 `main`에 커밋되어 있다면, GitHub에 **README 등 초기 파일 없는 빈 저장소**를 만들고 다음 명령으로 연결합니다. 실제 주소로 바꾸세요. 원격 업로드 기능은 본 CLI에 구현하지 않습니다.

```bash
git status --short
git log -3 --oneline
git remote add origin https://github.com/<계정>/<저장소>.git
git push -u origin main
```

`origin`이 이미 있으면 `git remote -v`로 주소를 확인하고 맞는 주소일 때 push만 실행합니다. 원격에 기존 커밋이 있다면 먼저 차이를 확인해야 하며 강제로 덮어쓰지 않습니다.

브랜치 작업 흐름이나 보너스 PR을 제출할 때는 기본 브랜치에서 `git switch -c feature/<작업명>`으로 분기한 뒤 의미 있는 추가 변경을 만듭니다. 해당 변경을 stage하고 `commit`과 `pr` 초안을 **실제 커밋 전에** 생성·검토한 다음, 직접 커밋·push하고 GitHub에서 PR을 작성합니다. 0절의 임시 샘플 시연은 이전 미션 저장소에 실제 PR을 만든 증빙을 대신하지 않습니다.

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
