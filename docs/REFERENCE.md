# 옵션과 동작 방식

[README로 돌아가기](../README.md)

## 전체 옵션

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

## 동작 구조와 품질 제어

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

## 안전 모드 및 비용 정책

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

## 팀 컨벤션 커스터마이징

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
