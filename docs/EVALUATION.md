[README로 돌아가기](../README.md) · [평가 답변](../REVIEW_QA.md)

# 평가 시연 상세 가이드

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

실제 생성 원문은 [커밋 초안](../examples/evaluation/commit.txt), [PR 4096](../examples/evaluation/pr-4096.txt), [PR 8192](../examples/evaluation/pr-8192.txt)에 보관했습니다. **원문은 AI가 반환한 초안이며 검토 완료본이 아닙니다.** 일반 A~G 시연은 3회 요청이고, 위 1024 추가 실험까지 포함한 이번 검증은 총 4회 요청했습니다.

발표에서는 “예산 변경 시 결과가 달라지는 것은 관찰했지만, 예산을 늘려도 더 길어지지는 않았습니다. 이번에는 8192 결과가 더 짧고 테스트 절차는 세 불릿으로 나뉘었습니다. 단일 실행 결과라 이를 일반적인 인과관계로 단정하지 않습니다”라고 설명할 수 있습니다.

검토가 필요한 실제 사례도 있었습니다. C단계에서 검사를 통과했다고 알려줬지만 일부 초안은 “테스트 미실행”이라고 썼고, 전송 시 마스킹한 이메일을 소스에 저장된 플레이스홀더처럼 설명했습니다. 최종 적용 시 각각 **“로컬 assert 검사 3개 통과”**, **“가짜 연락처 예시 파일 추가”**로 고쳐야 합니다. 형식 검증 통과만으로 사실관계가 검증되는 것은 아닙니다.
