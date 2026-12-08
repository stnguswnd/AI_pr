"""Read Git status/diff only; never stage, commit or push."""
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .safety import excluded


class GitError(RuntimeError):
    pass


@dataclass
class Snapshot:
    branch: str
    status: str
    diff: str
    changed: int
    selected: int
    omitted: int
    untracked: int


def run_git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "--literal-pathspecs", "-c", "core.quotePath=false", *args],
            capture_output=True, encoding="utf-8", errors="replace", timeout=30,
            check=False,
        )
    except FileNotFoundError as exc:
        raise GitError("Git이 설치되어 있지 않습니다.") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError("Git 명령 실행 시간이 30초를 초과했습니다.") from exc
    if result.returncode:
        raise GitError("Git 명령 실패: " + result.stderr.strip())
    return result.stdout


def collect(scope: str, max_files: int, excludes: list[str]) -> Snapshot:
    if not Path(".git").exists():
        raise GitError("Git 저장소 루트에서 실행하세요. 새 프로젝트는 먼저 git init을 실행하세요.")
    raw = run_git("status", "--porcelain=v1", "-z", "--branch", "--untracked-files=all")
    records = iter(raw.split("\0"))
    branch = "(알 수 없음)"
    changed = omitted = untracked = 0
    paths: list[str] = []
    statuses: list[str] = []
    selected = 0
    for record in records:
        if not record:
            continue
        if record.startswith("## "):
            branch = record[3:]
            continue
        code, path = record[:2], record[3:]
        original = next(records, "") if "R" in code or "C" in code else ""
        changed += 1
        if code == "??":
            untracked += 1
            continue
        if code in {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}:
            raise GitError("병합 충돌을 먼저 해결하고 다시 실행하세요.")
        if scope == "staged" and code[0] == " ":
            continue
        if scope == "worktree" and code[1] == " ":
            continue
        if excluded(path, excludes) or (original and excluded(original, excludes)):
            omitted += 1
            continue
        if selected >= max_files:
            omitted += 1
            continue
        selected += 1
        paths.append(path)
        if original:
            paths.append(original)
        statuses.append(f"{code} {path}" + (f" (이전: {original})" if original else ""))
    patches = []
    if paths:
        base = ["diff", "--no-ext-diff", "--no-textconv", "--no-color", "--unified=3"]
        if scope in {"all", "staged"}:
            patch = run_git(*base, "--cached", "--", *paths)
            if patch:
                patches.append("[STAGED: index 변경]\n" + patch)
        if scope in {"all", "worktree"}:
            patch = run_git(*base, "--", *paths)
            if patch:
                patches.append("[WORKTREE: 아직 stage하지 않은 변경]\n" + patch)
    return Snapshot(branch, "\n".join(statuses), "\n".join(patches), changed,
                    selected, omitted, untracked)
