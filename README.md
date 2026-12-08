# AI GitGen

**내가 바꾼 코드를 읽고, AI가 커밋 메시지와 PR 설명의 초안을 써주는 도구입니다.**

```bash
python main.py commit   # 커밋 메시지 만들기
python main.py pr       # PR 제목과 본문 만들기
```

Git 변경 내용을 Codyssey API의 `gpt-5-mini`에 보내고 결과를 터미널에 보여줍니다. 실제 커밋이나 GitHub 업로드는 사용자가 직접 합니다.

처음 사용한다면 **설치 → 키 설정 → 시연** 순서로 읽으세요. 이미 설치와 키 설정을 마쳤다면 3번부터 시작하면 됩니다.

## 1. 설치하기

Python **3.10 이상**과 Git이 필요합니다. 프로젝트 폴더를 터미널에서 열고 실행하세요.

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Python 버전이 3.10보다 낮다면, 설치된 상위 버전으로 가상환경을 만드세요. 예: `python3.12 -m venv .venv`.

위 명령과 아래 시연은 macOS/Linux 기준입니다. Windows PowerShell에서는 가상환경을 `.venv\Scripts\Activate.ps1`로 활성화합니다.

## 2. API 키 넣기

`.env`가 없다면 예시 파일을 복사하세요. **이미 키가 들어 있다면 이 단계는 건너뜁니다.**

```bash
cp .env.example .env
```

편집기로 `.env`를 열고 예시 값을 본인의 Codyssey API 키로 바꿉니다.

```dotenv
AI_API_KEY=본인의_API_키
```

실행할 때 현재 폴더의 `.env`를 자동으로 읽습니다. `.env`는 Git 업로드에서 제외되고, `.env.example`에는 예시 값만 둡니다. 터미널에 `AI_API_KEY`를 따로 설정했다면 그 값이 `.env`보다 우선합니다.

## 3. 평가 시연하기

**아래 순서대로 같은 터미널에서 진행하세요.** 가상환경을 활성화하고, `main.py`와 `.git`이 있는 프로젝트 루트에서 실행합니다.

이 시연에서는 파일 하나를 만들었다가 마지막에 지웁니다. 기존 작업이 있다면 [임시 저장소를 사용하는 상세 시연](docs/EVALUATION.md)을 이용하세요.

### ① 변경이 없을 때

```bash
git status --short
python main.py commit
```

첫 명령의 출력이 비어 있어야 합니다. 그러면 두 번째 명령에서 다음 안내를 확인할 수 있습니다.

```text
[INFO] 변경 사항이 없습니다.
[INFO] AI API 호출 횟수: 0
```

`git status`에 파일이 나온다면 기존 작업이 있는 상태입니다. 지우거나 덮어쓰지 말고 위의 상세 시연을 이용하세요.

### ② 설명할 코드 만들기

프로젝트 루트에 **`demo_greeting.py`를 새로 만들고** 아래 내용을 넣으세요. 같은 이름의 파일이 이미 있다면 상세 시연을 이용하세요.

```python
contact = "reviewer@example.com"  # 안전 모드 확인용 가짜 이메일


def greet(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("이름을 입력하세요")
    return f"안녕하세요, {cleaned}!"
```

그다음 이 파일을 Git의 커밋 준비 목록에 올립니다. 이를 **스테이징**이라고 합니다.

```bash
git add demo_greeting.py
git diff --cached
```

방금 작성한 코드가 `+` 표시와 함께 나오면 준비된 것입니다. 이후 `--scope staged`는 이 스테이징된 변경을 설명하라는 뜻입니다. **커밋·PR 초안을 모두 만들기 전에는 실제 커밋을 하지 마세요.**

### ③ 키가 없을 때

키를 지우지 않고, 이번 실행에서만 빈 값으로 바꿉니다.

```bash
AI_API_KEY='' python main.py commit --scope staged
echo $?
```

**확인할 것:** 키가 설정되지 않았다는 오류, API 호출 횟수 `0`, 마지막 종료 코드 `1`.

다음 명령부터는 다시 원래 키를 사용합니다.

### ④ 커밋 메시지 만들기

```bash
python main.py commit --scope staged
```

**확인할 것:** 변경 요약, `Commit Message` 구획, 제목 한 줄, 핵심 변경 불릿.

제목은 **50자 이내를 권장하고 최대 72자**까지 허용합니다. 생성 문구는 매번 달라질 수 있습니다.

### ⑤ PR 초안 만들기

```bash
python main.py pr --scope staged --max-tokens 4096 > /tmp/gitgen-pr-4096.txt
cat /tmp/gitgen-pr-4096.txt
```

결과를 파일에 저장하고 화면에서도 확인하는 명령입니다. `/tmp`에 저장하므로 분석할 Git 변경에 결과 파일이 섞이지 않습니다.

**확인할 것:** 80자 이내의 PR 제목과 아래 세 섹션, 각 섹션의 불릿 한 개 이상.

```markdown
## Why
- 변경 배경

## What
- 핵심 변경 사항

## How to Test
- 테스트 방법 또는 미실행 안내
```

배경을 알려주지 않으면 AI가 “작성자 확인 필요”라고 쓸 수 있습니다. 실제 사용할 때는 `--reason "변경한 이유"`를 붙이면 도움이 됩니다.

### ⑥ 설정을 바꿔 비교하기

파일을 수정하지 않은 상태에서 토큰 예산만 8192로 바꿉니다.

```bash
python main.py pr --scope staged --max-tokens 8192 > /tmp/gitgen-pr-8192.txt
cat /tmp/gitgen-pr-8192.txt
```

⑤와 ⑥의 결과를 열어 **길이, 설명의 구체성, 빠진 변경 사항**을 비교하세요. 두 실행 모두 성공했는지도 확인합니다.

`--max-tokens`는 “이만큼 길게 써라”가 아니라 **생성에 쓸 수 있는 토큰의 상한**입니다. 값을 높여도 반드시 길어지지 않습니다. 실제 검증에서도 4096 결과는 593자, 8192 결과는 526자였습니다. 이는 별도 샘플로 측정한 결과이며, 지금 시연의 출력과 같을 필요는 없습니다.

기본 모델은 임의의 `temperature` 값을 지원하지 않을 수 있어, 이 시연에서는 평가 조건의 “temperature 또는 max-tokens” 중 후자를 사용합니다.

### ⑦ 안전 모드 확인하고 마치기

아래 명령은 **API를 호출하지 않고 전송할 내용만** 보여줍니다.

```bash
python main.py pr --scope staged --safe-mode --preview
python main.py pr --scope staged --no-safe-mode --preview
```

**확인할 것:** 안전 모드 ON에서는 가짜 이메일이 `[REDACTED]`로 바뀌고, OFF에서는 `reviewer@example.com`이 그대로 보입니다.

시연을 마쳤다면 **②에서 새로 만든 파일만** 스테이징에서 빼고 지웁니다.

```bash
git restore --staged -- demo_greeting.py
rm demo_greeting.py
git status --short
```

마지막 출력이 비어 있으면 시연 전 상태로 돌아온 것입니다. 이 순서를 한 번씩 실행하면 실제 API 요청은 **총 3회**입니다. 실패한 요청을 다시 실행하면 횟수가 늘어납니다.

## 4. 실제 작업에서 사용하기

평소에는 변경한 파일을 `git add`한 다음 아래 두 명령을 사용하면 됩니다.

```bash
python main.py commit --scope staged
python main.py pr --scope staged --reason "이 변경이 필요한 이유"
```

결과를 검토하고, 커밋 메시지나 GitHub PR 작성 화면에 복사하세요. 출력에 구분선과 변경 요약도 포함되므로 필요한 구획만 복사합니다.

| 하고 싶은 일 | 붙일 옵션 |
| --- | --- |
| 변경 배경 전달 | `--reason "빈 이름으로 인사하는 오류 수정"` |
| 요구사항 전달 | `--requirements "빈 이름은 오류로 처리"` |
| 테스트 상황 전달 | `--test-plan "아직 미실행. 빈 이름 입력 확인 예정"` |
| 팀 작성 규칙 지정 | `--convention "fix(cli): 형식의 한국어 제목"` |
| 특정 파일 제외 | `--exclude '*.csv'` |
| 전송 내용 먼저 확인 | `--preview` |

다른 저장소에서는 이 도구의 가상환경을 활성화한 채 대상 저장소 루트로 이동해 `ai-gitgen commit` 또는 `ai-gitgen pr`을 실행합니다. 키는 그 저장소의 `.env`나 환경변수에 설정해야 합니다.

## 5. 알아둘 점

- **현재 미커밋 변경을 설명합니다.** 이미 커밋한 브랜치 전체를 비교하는 기능은 없습니다.
- **AI 초안은 검토가 필요합니다.** 변경 이유를 잘못 추정하거나 실제 테스트 결과와 다른 설명을 쓸 수 있습니다.
- **안전 모드는 기본 ON입니다.** 민감 파일을 제외하고 키·이메일 등을 마스킹합니다. 기본 전송량은 최대 10개 파일, 200줄, 20,000자입니다.
- **모든 비밀을 찾아내지는 못합니다.** 전송 전에 `--preview`로 확인하세요. `.env`와 실제 키를 커밋하지 마세요.
- **생성 명령 한 번당 API 요청은 최대 1회입니다.** 자동 재시도는 없으며, 키 누락·변경 없음·preview는 요청하지 않습니다.

전체 옵션과 정확한 제한 정책은 [옵션·동작 설명](docs/REFERENCE.md)에 있습니다.

## 6. 오류가 나면

| 화면에 나온 내용 | 확인할 것 |
| --- | --- |
| 변경 사항이 없습니다 | 실제 변경이 있는지 확인합니다. 새 파일은 `git add`해야 합니다. |
| API 키가 설정되지 않았습니다 | `.env`의 키를 확인합니다. 셸에 빈 키를 설정했다면 `unset AI_API_KEY`로 해제합니다. |
| HTTP 401 / 403 | 키 유효성과 모델 사용 권한을 확인합니다. |
| HTTP 429 | 잔액이나 요청 한도를 확인합니다. |
| 토큰 한도로 잘렸습니다 | `--max-tokens`를 늘려 다시 실행합니다. |
| Git 저장소 루트에서 실행하세요 | `main.py`가 아니라 현재 터미널 위치가 Git 저장소 루트인지 확인합니다. |

## 7. 검증 결과와 참고 자료

```bash
python -m unittest discover -s tests -v
```

자동 테스트 **25개 통과**, 실제 API를 통한 커밋·PR 생성과 토큰 예산 비교를 확인했습니다. 자동 테스트는 모의 API를 사용하므로 비용이 들지 않습니다.

- [평가 질문 18개에 대한 답변](REVIEW_QA.md): 설계 이유, 파라미터, 한계와 개선 방향
- [상세 시연 가이드](docs/EVALUATION.md): 임시 저장소 준비, 자동 형식 검사, 실제 측정 기록
- [실제 커밋 출력](examples/evaluation/commit.txt) · [PR 4096](examples/evaluation/pr-4096.txt) · [PR 8192](examples/evaluation/pr-8192.txt)

코드는 `main.py`에서 시작합니다. `gitgen/git.py`는 Git 수집, `generation.py`는 프롬프트·API·출력 처리, `safety.py`는 마스킹, `cli.py`는 전체 실행 순서를 담당합니다.

## 8. GitHub에 올리기

로컬 커밋을 마친 뒤 GitHub에 **빈 저장소**를 만들고 연결하세요.

```bash
git remote add origin https://github.com/계정/저장소.git
git push -u origin main
```

이미 `origin`이 있다면 `git remote -v`로 주소를 확인하고 맞는 주소일 때 push만 실행합니다. GitHub 업로드는 이 CLI가 자동으로 수행하지 않습니다.
