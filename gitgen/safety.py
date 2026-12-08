"""Best-effort redaction, exclusion and prompt budgets."""
import fnmatch
import re
from pathlib import PurePosixPath


def clean(text: str) -> str:
    # Strip terminal escape sequences and controls from Git and model output.
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    return "".join(c for c in text if c in "\n\t" or (c.isprintable()))


def redact(text: str, key: str = "") -> str:
    if key:
        text = text.replace(key, "[REDACTED]")
    text = re.sub(r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)",
                  "[REDACTED PRIVATE KEY]", text, flags=re.S)
    patterns = [
        r"\bsk-[A-Za-z0-9_-]{8,}",
        r"\b(?:gh[pousr]_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]{10,})",
        r"\bAKIA[A-Z0-9]{16}\b",
        r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        r"(?i)(?<=bearer )[A-Za-z0-9._~+/=-]+",
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",
    ]
    for pattern in patterns:
        text = re.sub(pattern, "[REDACTED]", text)
    # Redact an entire assigned value (including spaces and quoted JSON values).
    text = re.sub(
        r'''(?im)((?:["']?)(?:[\w-]*(?:api[_-]?key|secret|password|passwd|token)[\w-]*)(?:["']?)\s*[:=]\s*)[^\r\n]+''',
        r"\1[REDACTED]", text,
    )
    return clean(text)


def excluded(path: str, extra: list[str]) -> bool:
    parts = PurePosixPath(path).parts
    name = PurePosixPath(path).name.lower()
    sensitive = any(p.lower() == ".ssh" for p in parts) or name.startswith(".env")
    sensitive |= name.endswith((".pem", ".key", ".p12", ".pfx"))
    sensitive |= name in {"credentials", "credentials.json", "secrets.json", "id_rsa", "id_ed25519"}
    return sensitive or any(fnmatch.fnmatchcase(path, p) for p in extra)


def limit_diff(diff: str, max_lines: int, max_chars: int) -> tuple[str, bool]:
    lines = diff.splitlines(keepends=True)
    shortened = "".join(lines[:max_lines])[:max_chars]
    return shortened, shortened != diff
