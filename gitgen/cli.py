import argparse
import json
import math
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from .generation import GenerationError, normalize, prompt, render, request_draft
from .git import GitError, collect
from .safety import clean, limit_diff, redact


def positive(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("양수를 입력하세요.")
    return number


def finite_positive(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("유한한 양수를 입력하세요.")
    return number


def temperature_value(value: str) -> float:
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 2:
        raise argparse.ArgumentTypeError("temperature는 0~2 사이여야 합니다.")
    return number


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Git 변경으로 한국어 커밋 메시지와 PR 초안을 생성합니다.")
    p.add_argument("command", choices=["commit", "pr"])
    p.add_argument("--model", "-model", default="gpt-5-mini")
    p.add_argument("--temperature", "-temperature", type=temperature_value, default=None,
                   help="기본: 서버 기본값 사용. 모델이 지원할 때만 지정")
    p.add_argument("--max-tokens", "-max-tokens", type=positive, default=4096,
                   help="max_completion_tokens로 전달 (기본 4096)")
    p.add_argument("--timeout", type=finite_positive, default=90)
    p.add_argument("--scope", choices=["all", "staged", "worktree"], default="all")
    safety = p.add_mutually_exclusive_group()
    safety.add_argument("--safe-mode", "-safe-mode", dest="safe", action="store_true")
    safety.add_argument("--no-safe-mode", dest="safe", action="store_false")
    p.set_defaults(safe=True)
    p.add_argument("--max-files", type=positive, default=10)
    p.add_argument("--max-lines", type=positive, default=200)
    p.add_argument("--max-chars", type=positive, default=20000)
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    p.add_argument("--reason", default="", help="변경 이유")
    p.add_argument("--requirements", default="", help="요구사항/이슈 맥락")
    p.add_argument("--test-plan", default="", help="테스트 절차 및 실제 수행 여부")
    p.add_argument("--convention", default="Conventional Commits: feat/fix/docs/refactor/test/chore 중 적절한 prefix와 한국어 제목",
                   help="팀의 prefix, scope, 문체 규칙")
    p.add_argument("--preview", action="store_true", help="API 호출 없이 전송할 메시지를 확인")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    load_dotenv(dotenv_path=Path.cwd() / ".env", override=False, interpolate=False)
    key = os.environ.get("AI_API_KEY", "").strip()
    calls = 0
    def log(message: str) -> None:
        print(redact(message, key), file=sys.stderr)
    try:
        # Even explicit unsafe mode has a hard ceiling against accidental huge bills.
        snapshot = collect(args.scope, min(args.max_files, 100) if args.safe else 100, args.exclude)
        log(f"[INFO] Git status 수집 완료: {snapshot.changed}개 파일 변경 감지")
        log(f"[INFO] 현재 브랜치: {snapshot.branch}")
        if not snapshot.changed:
            log("[INFO] 변경 사항이 없습니다.")
            return 0
        if snapshot.untracked:
            log(f"[WARN] 미추적 파일 {snapshot.untracked}개는 내용 수집에서 제외됩니다. 포함하려면 git add <파일> 후 실행하세요.")
        if snapshot.omitted:
            log(f"[WARN] 민감 파일/제외 패턴/파일 수 제한으로 {snapshot.omitted}개 파일을 제외했습니다.")
        if not snapshot.diff:
            log("[INFO] 선택한 범위에 전송할 변경 사항이 없습니다.")
            return 0
        log(f"[INFO] Git diff 수집 완료: {len(snapshot.diff.splitlines())}줄")
        transform = (lambda value: redact(value, key)) if args.safe else (lambda value: clean(value.replace(key, "[REDACTED]") if key else value))
        # Mask before truncating, so a partial key/private-key block cannot leak at the boundary.
        diff, truncated = limit_diff(transform(snapshot.diff),
                                    min(args.max_lines, 5000) if args.safe else 5000,
                                    min(args.max_chars, 200000) if args.safe else 200000)
        if truncated:
            log("[WARN] 전송량 제한으로 diff 일부만 사용합니다. 초안은 전체 변경을 대표하지 않을 수 있습니다.")
        if not args.safe:
            log("[WARN] 안전 모드 OFF: 일반 비밀 패턴/개인정보를 마스킹하지 않습니다.")
        context = {"branch": transform(snapshot.branch)[:1000], "scope": args.scope,
                   "status": transform(snapshot.status)[:20000], "diff": diff,
                   "omitted_files": snapshot.omitted, "untracked_files": snapshot.untracked,
                   "diff_truncated": truncated}
        for name in ("reason", "requirements", "test_plan"):
            context[name] = transform(getattr(args, name))[:4000]
        messages = prompt(args.command, context, transform(args.convention)[:4000])
        if args.preview:
            print(json.dumps(messages, ensure_ascii=False, indent=2))
            return 0
        if not key:
            raise GenerationError('AI_API_KEY 환경변수가 설정되지 않았습니다. export AI_API_KEY="YOUR_KEY"')
        log("[INFO] AI API 요청 중...")
        calls += 1
        raw = request_draft(messages, key, args.model, args.temperature, args.max_tokens, args.timeout)
        data, warnings = normalize(raw, args.command)
        for warning in warnings:
            log("[WARN] " + warning)
        log("[DONE] 초안 생성 완료. 변경 사실과 테스트 수행 여부를 검토한 뒤 적용하세요.")
        print(redact(render(data, args.command), key))
        return 0
    except (GitError, GenerationError) as exc:
        log("[ERROR] " + str(exc))
        return 1
    except KeyboardInterrupt:
        log("[ERROR] 사용자가 실행을 중단했습니다.")
        return 130
    finally:
        log(f"[INFO] AI API 호출 횟수: {calls}")
