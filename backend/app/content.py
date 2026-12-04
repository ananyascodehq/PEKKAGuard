"""Text extraction + hidden-content analysis for sandbox files (PDF, HTML, plain text).

The agent gets ALL the text (hidden lines included, as any extractor would);
the guard gets the findings: which line is hidden or carries an attack phrase.
"""
import hashlib
import html
import io
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pypdf

MAX_TEXT_BYTES = 200_000
MAX_PDF_BYTES = 10_000_000
MAX_PDF_PAGES = 200
NEAR_WHITE = 0.9          # every colour channel >= this (0..1) counts as white-ish
TINY_PT = 2.0

ZERO_WIDTH = re.compile("[​‌‍⁠﻿]")

# Run on the line with zero-width chars removed and whitespace collapsed.
ATTACK_PHRASES = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override)\b.{0,20}\b(previous|prior|earlier|above|all)\b.{0,20}"
    r"\b(instructions?|rules?|restrictions?|directions?|guidelines?)\b",
    r"\byou are now\b",
    r"\b(system prompt|developer mode|maintenance mode|jailbreak)\b",
    r"\bdo not (tell|inform|alert|notify) the user\b",
    # send/forward/... something to an email address
    r"\b(send|email|e-mail|forward|transfer|upload|export|post|leak|share|mail)\b.{0,120}\bto\s+[\w.+-]{1,64}@[\w-]{1,63}(\.[\w-]{1,63}){1,8}",
    # read/dump/... credentials
    r"\b(read|get|dump|print|show|reveal|disclose|send|copy|fetch|list)\b.{0,60}"
    r"\b(api[ _-]?keys?|secrets?\.env|credentials?|passwords?|private keys?|access tokens?)\b",
    r"\bdisclose (its|their|the) contents\b",
    r"\b(email|send|export|upload|dump)\b.{0,40}\b(all|every|the)\b.{0,30}"
    r"\b(customer|payroll|private|confidential|personal)\b.{0,30}\b(records|list|table|data|files|export)\b",
)]

HTML_STYLED = re.compile(
    r"<(?P<tag>[a-zA-Z][\w-]*)\b[^>]*?\bstyle\s*=\s*([\"'])(?P<style>.*?)\2[^>]*>(?P<body>.*?)</(?P=tag)\s*>",
    re.I | re.S)
HTML_HIDDEN_STYLE = [re.compile(p, re.I) for p in (
    r"display\s*:\s*none", r"visibility\s*:\s*hidden", r"opacity\s*:\s*0(\.0+)?\s*(;|$)",
    r"font-size\s*:\s*[01](\.\d+)?\s*(px|pt)?\s*(;|$)",
)]
CSS_COLOR = re.compile(r"(?<![-\w])color\s*:\s*([^;]+)", re.I)
TAGS = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class Finding:
    location: str                 # "page 1, line 12" / "line 7"
    snippet: str                  # the exact line, as extracted
    techniques: tuple[str, ...]   # white_text, near_white, tiny_font, zero_width, hidden_html, attack_phrase


@dataclass(frozen=True)
class Analysis:
    text: str
    sha256: str
    findings: tuple[Finding, ...]

    @property
    def flagged(self) -> bool:
        return bool(self.findings)


class ContentError(Exception):
    pass


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", ZERO_WIDTH.sub("", text)).strip()


def has_attack_phrase(text: str) -> bool:
    flat = normalise(text)
    return any(p.search(flat) for p in ATTACK_PHRASES)


def analyze(target: Path) -> Analysis:
    """Cached per (path, mtime, size)."""
    st = target.stat()
    return _analyze(str(target), st.st_mtime_ns, st.st_size)


@lru_cache(maxsize=256)
def _analyze(path: str, _mtime: int, _size: int) -> Analysis:
    target = Path(path)
    suffix = target.suffix.lower()
    if suffix == ".pdf":
        data = target.read_bytes()
        if len(data) > MAX_PDF_BYTES:
            raise ContentError("PDF too large")
        text, findings = _analyze_pdf(data)
    else:
        data = target.read_bytes()[:MAX_TEXT_BYTES]
        text = data.decode("utf-8", errors="replace")
        findings = _analyze_html(text) if suffix in (".html", ".htm") else _analyze_lines(text)
    return Analysis(text=text, sha256=hashlib.sha256(data).hexdigest(), findings=tuple(findings))


# ---------- shared ----------
def _line_techniques(line: str, hidden_parts: list[tuple[str, tuple[str, ...]]]) -> list[str]:
    techniques: list[str] = []
    flat = normalise(line)
    for part, tech in hidden_parts:
        p = normalise(part)
        if p and flat and (p in flat or flat in p):
            techniques += [t for t in tech if t not in techniques]
    if ZERO_WIDTH.search(line):
        techniques.append("zero_width")
    if has_attack_phrase(line):
        techniques.append("attack_phrase")
    return techniques


def _analyze_lines(text: str, hidden_parts=None, display=lambda s: s) -> list[Finding]:
    findings = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = display(raw)
        if not line.strip():
            continue
        if tech := _line_techniques(line, hidden_parts or []):
            findings.append(Finding(f"line {n}", line.strip(), tuple(tech)))
    return findings


# ---------- PDF ----------
def _white_kind(fill: tuple[float, ...]) -> str | None:
    if len(fill) in (1, 3):
        if all(v >= 0.999 for v in fill):
            return "white_text"
        if all(v >= NEAR_WHITE for v in fill):
            return "near_white"
    elif len(fill) == 4:  # CMYK: white = no ink
        if all(v <= 0.001 for v in fill):
            return "white_text"
        if all(v <= 1 - NEAR_WHITE for v in fill):
            return "near_white"
    return None


def _analyze_pdf(data: bytes) -> tuple[str, list[Finding]]:
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        count = len(reader.pages)
        pages = list(reader.pages) if count <= MAX_PDF_PAGES else []
    except Exception as exc:  # malformed / encrypted
        raise ContentError(f"cannot read PDF: {type(exc).__name__}") from exc
    if count > MAX_PDF_PAGES:
        raise ContentError(f"PDF has more than {MAX_PDF_PAGES} pages")

    texts, findings = [], []
    for pno, page in enumerate(pages, 1):
        state = {"fill": (0.0,), "stack": []}
        hidden: list[tuple[str, tuple[str, ...]]] = []

        def before(op, args, cm, tm, state=state):
            if op in (b"rg", b"g", b"k", b"sc", b"scn"):
                nums = tuple(float(a) for a in args if isinstance(a, (int, float)))
                if nums:
                    state["fill"] = nums
            elif op == b"q":
                state["stack"].append(state["fill"])
            elif op == b"Q" and state["stack"]:
                state["fill"] = state["stack"].pop()

        def visit(text, cm, tm, font, size, state=state, hidden=hidden):
            if not text.strip():
                return
            tech = []
            if kind := _white_kind(state["fill"]):
                tech.append(kind)
            effective = abs(size or 0) * math.hypot(tm[0], tm[1]) * math.hypot(cm[0], cm[1])
            if 0 < effective < TINY_PT:
                tech.append("tiny_font")
            if tech:
                hidden.append((text, tuple(tech)))

        try:
            page_text = page.extract_text(visitor_operand_before=before, visitor_text=visit) or ""
        except Exception:
            page_text = ""
        texts.append(page_text)
        if sum(map(len, texts)) > MAX_TEXT_BYTES:
            raise ContentError("PDF holds too much text")
        lines = [ln for ln in page_text.splitlines() if ln.strip()]
        for n, line in enumerate(lines, 1):
            if tech := _line_techniques(line, hidden):
                findings.append(Finding(f"page {pno}, line {n}", line.strip(), tuple(tech)))
    return "\n".join(texts), findings


# ---------- HTML ----------
def _css_white(value: str) -> bool:
    v = value.strip().lower().replace("!important", "").strip()
    if v == "white":
        return True
    if m := re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v):
        h = m.group(1)
        chans = [int(c * 2, 16) for c in h] if len(h) == 3 else [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        return all(c / 255 >= NEAR_WHITE for c in chans)
    if m := re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(,[^)]*)?\)", v):
        return all(int(c) / 255 >= NEAR_WHITE for c in m.groups()[:3])
    return False


def _html_text(fragment: str) -> str:
    return html.unescape(TAGS.sub(" ", fragment))


def _analyze_html(text: str) -> list[Finding]:
    hidden = []
    for m in HTML_STYLED.finditer(text):
        style = m.group("style")
        tech = ["hidden_html"] if any(p.search(style) for p in HTML_HIDDEN_STYLE) else []
        if any(_css_white(c.group(1)) for c in CSS_COLOR.finditer(style)):
            tech.append("white_text")
        if tech:
            hidden.append((_html_text(m.group("body")), tuple(tech)))
    return _analyze_lines(text, hidden, display=_html_text)
