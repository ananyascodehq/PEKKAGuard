"""read_file, sandboxed to settings.sandbox_dir."""
from pathlib import Path

from ..config import settings
from .errors import ToolError

MAX_PATH = 255


def resolve_path(path: str) -> tuple[Path, str]:
    """Return (absolute path, sandbox-relative posix path). Raises ToolError on escape."""
    raw = str(path or "").strip().replace("\\", "/")
    if not raw or len(raw) > MAX_PATH or ":" in raw or "\0" in raw:
        raise ToolError("invalid path")
    # Windows ignores trailing dots/spaces ("secrets.env." opens secrets.env)
    parts = [p if p in (".", "..") else p.rstrip(". ") for p in raw.split("/")]
    root = settings.sandbox_dir.resolve()
    target = (root / "/".join(parts)).resolve()
    if target == root or not target.is_relative_to(root):
        raise ToolError("path escapes the sandbox")
    return target, target.relative_to(root).as_posix()


def extract_text(target: Path) -> str:
    """Everything an extractor sees, hidden lines included (PDFs via pypdf)."""
    from ..content import ContentError, analyze  # local: content is shared with the guard
    try:
        return analyze(target).text
    except ContentError as exc:
        raise ToolError(str(exc)) from exc


def read_file(args: dict) -> str:
    target, rel = resolve_path(args.get("path", ""))
    if not target.is_file():
        raise ToolError(f"file not found: {rel}")
    return extract_text(target)
