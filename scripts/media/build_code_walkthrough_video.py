"""Build mentor-style 1080p line-by-line code walkthrough videos for PTC1 team members.

Each video follows a progressive four-stage lesson structure:
1. Member responsibilities from the team task assignment document.
2. Architecture overview with an SVG data-flow diagram and file map.
3. Deep code walkthroughs extracted live from repository source files with Pygments
   syntax highlighting, active-line spotlight, mentor board ("why" + "what breaks if
   removed/wrong" + I/O examples), and dedicated step-by-step mental-model trace slides.
4. Summary takeaways and likely defense-committee Q&A.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Sequence

from playwright.sync_api import Page, sync_playwright
from pygments import lex
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.token import Token

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import MEDIA_DIR, REPO_ROOT

DEFAULT_OUTPUT_DIR: Path = MEDIA_DIR / "code_walkthrough"
DEFAULT_VOICE: str = "vi-VN-NamMinhNeural"
DEFAULT_RATE: str = "+0%"
DEFAULT_TTS_ENGINE: str = "edge"
DEFAULT_GTTS_TEMPO: float = 1.08
FRAME_WIDTH: int = 1920
FRAME_HEIGHT: int = 1080
FPS: int = 24
MAX_VISIBLE_CODE_LINES: int = 22
TTS_MAX_RETRIES: int = 8
TTS_CONCURRENCY: int = 1
TTS_PACING_DELAY_S: float = 0.3
TTS_ATTEMPT_TIMEOUT_S: float = 25.0
VALID_SLIDE_KINDS: tuple[str, ...] = ("title", "tasks", "overview", "code", "trace", "qa", "summary")
VALID_LAYERS: tuple[str, ...] = ("client", "api", "service", "data", "ml", "external")
_LINE_REF_RE = re.compile(r"dòng\s+(\d+)(?:\s*(?:đến|tới|[-–])\s*(\d+))?", re.IGNORECASE)


@dataclass(frozen=True)
class FileMapItem:
    """Single row in the member's overview file-map table."""

    path: str
    role: str
    layer: str


@dataclass(frozen=True)
class DiagramNode:
    """Node rendered in the overview SVG architecture diagram."""

    id: str
    label: str
    sublabel: str
    layer: str = "service"


@dataclass(frozen=True)
class DiagramEdge:
    """Directed edge between two nodes in the overview SVG architecture diagram."""

    src: str
    dst: str
    label: str = ""


@dataclass(frozen=True)
class CodeSnippet:
    """Pointer to an exact 1-based line range inside a real repository source file."""

    snippet_id: str
    file_path: str
    start_line: int
    end_line: int
    language: str
    title: str


@dataclass(frozen=True)
class Beat:
    """Single narrated slide beat synchronized to one TTS clip and subtitle cue."""

    kind: str
    section_label: str
    heading: str
    narration: str
    subheading: str = ""
    subtitle: str = ""
    speech_text: str = ""
    snippet_id: Optional[str] = None
    highlight_lines: tuple[int, ...] = ()
    board_title: str = ""
    board_points: tuple[str, ...] = ()
    why_note: str = ""
    pitfall_note: str = ""
    io_example: str = ""
    badge: str = ""
    active_task_indices: tuple[int, ...] = ()
    active_node_id: Optional[str] = None
    trace_input: str = ""
    trace_steps: tuple[tuple[str, str, str], ...] = ()
    trace_output: str = ""
    qa_items: tuple[tuple[str, str], ...] = ()
    pause_after_s: float = 0.28

    @property
    def tts_text(self) -> str:
        """Return the phonetic TTS script when provided, else fall back to ``narration``."""
        return self.speech_text.strip() or self.narration


@dataclass(frozen=True)
class MemberLesson:
    """Full lesson specification for one team member walkthrough video."""

    key: str
    output_filename: str
    member_name: str
    role_title: str
    accent_color: str
    episode_number: int
    tasks: tuple[tuple[str, str], ...]
    file_map: tuple[FileMapItem, ...]
    diagram_nodes: tuple[DiagramNode, ...]
    diagram_edges: tuple[DiagramEdge, ...]
    snippets: tuple[CodeSnippet, ...]
    beats: tuple[Beat, ...]
    summary_points: tuple[str, ...]
    defense_qa: tuple[tuple[str, str], ...]
    tags: tuple[str, ...] = field(default_factory=tuple)
    require_deep_notes: bool = False
    require_full_task_coverage: bool = False


@dataclass(frozen=True)
class LoadedSnippet:
    """Real source lines and pre-highlighted HTML lines for one CodeSnippet."""

    spec: CodeSnippet
    raw_lines: tuple[str, ...]
    html_lines: tuple[str, ...]


def read_repo_file_lines(file_path: str, repo_root: Path = REPO_ROOT) -> list[str]:
    """Read a UTF-8 repository source file into lines without trailing line endings.

    Args:
        file_path: Repository-relative POSIX/Windows path string.
        repo_root: Repository root directory used to resolve ``file_path``.

    Returns:
        List of source lines in original file order.

    Raises:
        ValueError: If the path escapes ``repo_root`` or does not exist as a file.
    """
    resolved = (repo_root / file_path).resolve()
    root_resolved = repo_root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Code path escapes repository root: {file_path}") from exc
    if not resolved.is_file():
        raise ValueError(f"Source file not found: {file_path} (resolved: {resolved})")
    return resolved.read_text(encoding="utf-8").splitlines()


def highlight_lines_per_line(code_text: str, language: str) -> list[str]:
    """Syntax-highlight source code with Pygments so every line has balanced HTML spans.

    Splitting pre-formatted HTML strings on newlines can leave unclosed ``<span>`` tags
    inside multiline strings or comments. Grouping raw Pygments tokens per newline keeps
    every individual line self-contained so active-line spotlight CSS never corrupts layout.

    Args:
        code_text: Raw snippet source text joined with ``\\n``.
        language: Pygments lexer name (e.g. ``python``, ``dart``, ``typescript``).

    Returns:
        List of safe HTML strings, one per line of ``code_text``.
    """
    lexer = get_lexer_by_name(language, stripnl=False)
    formatter = HtmlFormatter(nowrap=True, noclasses=False)
    ttype_to_cls = formatter._get_css_class  # type: ignore[attr-defined]

    rendered_lines: list[str] = []
    current_parts: list[str] = []

    for ttype, value in lex(code_text, lexer):
        css_cls = ttype_to_cls(ttype) if ttype not in (Token.Text, Token.Whitespace) else ""
        chunks = value.split("\n")
        for idx, chunk in enumerate(chunks):
            if chunk:
                escaped = html.escape(chunk)
                if css_cls:
                    current_parts.append(f'<span class="{css_cls}">{escaped}</span>')
                else:
                    current_parts.append(escaped)
            if idx < len(chunks) - 1:
                rendered_lines.append("".join(current_parts) or " ")
                current_parts = []

    rendered_lines.append("".join(current_parts) or " ")
    # Use split("\n") so a trailing empty source line is preserved and matches raw_lines length.
    expected_count = len(code_text.split("\n")) or 1
    if len(rendered_lines) > expected_count and rendered_lines[-1].strip() == "":
        rendered_lines = rendered_lines[:expected_count]
    while len(rendered_lines) < expected_count:
        rendered_lines.append(" ")
    return rendered_lines


def verify_narration_line_refs(
    beat: Beat,
    loaded_snippet: LoadedSnippet,
    beat_idx: int,
    lesson_key: str,
) -> None:
    """Verify every Vietnamese line reference in subtitle/narration/TTS matches highlight_lines.

    Blank lines inside a contiguous spoken range are ignored so ranges like
    ``dòng 182 đến 194`` do not fail solely because line 186 is empty, while any
    non-blank line mentioned or endpoint outside ``highlight_lines`` raises immediately.

    Args:
        beat: Code beat to inspect.
        loaded_snippet: Loaded source lines for ``beat.snippet_id``.
        beat_idx: Zero-based beat index for contextual error messages.
        lesson_key: Lesson identifier for contextual error messages.

    Raises:
        ValueError: If any spoken line number or non-blank line inside a spoken range
            is not included in ``beat.highlight_lines``.
    """
    hl_set = set(beat.highlight_lines)
    if not hl_set:
        return
    start_ln = loaded_snippet.spec.start_line
    raw_lines = loaded_snippet.raw_lines
    texts = (beat.subtitle or beat.narration, beat.narration, beat.speech_text)
    seen_matches: set[tuple[int, int]] = set()
    for text in texts:
        if not text:
            continue
        for match in _LINE_REF_RE.finditer(text):
            a = int(match.group(1))
            z = int(match.group(2)) if match.group(2) else a
            if (a, z) in seen_matches:
                continue
            seen_matches.add((a, z))
            if a > z:
                raise ValueError(
                    f"[{lesson_key}] Beat #{beat_idx} has reversed line reference '{match.group(0)}'."
                )
            if a not in hl_set or z not in hl_set:
                raise ValueError(
                    f"[{lesson_key}] Beat #{beat_idx} ('{beat.heading}') mentions '{match.group(0)}' "
                    f"which does not match highlight_lines {sorted(hl_set)}."
                )
            missing_nonblank: list[int] = []
            for ln in range(a, z + 1):
                rel = ln - start_ln
                is_blank = 0 <= rel < len(raw_lines) and not raw_lines[rel].strip()
                if not is_blank and ln not in hl_set:
                    missing_nonblank.append(ln)
            if missing_nonblank:
                raise ValueError(
                    f"[{lesson_key}] Beat #{beat_idx} ('{beat.heading}') mentions '{match.group(0)}' "
                    f"but non-blank lines {missing_nonblank} are not highlighted."
                )


def validate_and_load_lesson(
    lesson: MemberLesson,
    repo_root: Path = REPO_ROOT,
) -> dict[str, LoadedSnippet]:
    """Validate every lesson field, source line range, and beat reference before rendering.

    Args:
        lesson: Complete lesson definition for one member.
        repo_root: Repository root used to resolve snippet source paths.

    Returns:
        Mapping from ``snippet_id`` to loaded source lines and per-line HTML.

    Raises:
        ValueError: On missing files, out-of-bounds line numbers, empty narration,
            mismatched spoken line references, missing deep notes (when enabled), or
            invalid slide kinds / snippet references.
    """
    if not lesson.key.strip():
        raise ValueError("Lesson key must not be empty.")
    if not lesson.tasks:
        raise ValueError(f"[{lesson.key}] Lesson must declare at least one task.")
    if not lesson.beats:
        raise ValueError(f"[{lesson.key}] Lesson must declare at least one beat.")

    loaded: dict[str, LoadedSnippet] = {}
    file_cache: dict[str, list[str]] = {}

    for snip in lesson.snippets:
        if snip.snippet_id in loaded:
            raise ValueError(f"[{lesson.key}] Duplicate snippet_id: {snip.snippet_id}")
        if snip.start_line < 1:
            raise ValueError(
                f"[{lesson.key}] Snippet '{snip.snippet_id}' start_line must be >= 1, got {snip.start_line}"
            )
        if snip.start_line > snip.end_line:
            raise ValueError(
                f"[{lesson.key}] Snippet '{snip.snippet_id}' start_line ({snip.start_line}) > end_line ({snip.end_line})"
            )

        if snip.file_path not in file_cache:
            file_cache[snip.file_path] = read_repo_file_lines(snip.file_path, repo_root=repo_root)
        all_lines = file_cache[snip.file_path]
        if snip.end_line > len(all_lines):
            raise ValueError(
                f"[{lesson.key}] Snippet '{snip.snippet_id}' end_line ({snip.end_line}) exceeds "
                f"{snip.file_path} total lines ({len(all_lines)})"
            )

        raw_slice = tuple(all_lines[snip.start_line - 1 : snip.end_line])
        joined = "\n".join(raw_slice)
        html_slice = tuple(highlight_lines_per_line(joined, snip.language))
        loaded[snip.snippet_id] = LoadedSnippet(
            spec=snip,
            raw_lines=raw_slice,
            html_lines=html_slice,
        )

    valid_nodes = {node.id for node in lesson.diagram_nodes}
    for idx, beat in enumerate(lesson.beats):
        if beat.kind not in VALID_SLIDE_KINDS:
            raise ValueError(
                f"[{lesson.key}] Beat #{idx} has invalid kind '{beat.kind}', expected one of {VALID_SLIDE_KINDS}"
            )
        if not beat.narration.strip():
            raise ValueError(f"[{lesson.key}] Beat #{idx} has empty narration.")
        if beat.pause_after_s < 0:
            raise ValueError(f"[{lesson.key}] Beat #{idx} pause_after_s must be >= 0.")
        if beat.active_node_id is not None and beat.active_node_id not in valid_nodes:
            raise ValueError(
                f"[{lesson.key}] Beat #{idx} references unknown diagram node '{beat.active_node_id}'"
            )
        for t_idx in beat.active_task_indices:
            if t_idx < 0 or t_idx >= len(lesson.tasks):
                raise ValueError(
                    f"[{lesson.key}] Beat #{idx} task index {t_idx} out of range (0..{len(lesson.tasks) - 1})"
                )
        if beat.kind == "code":
            if not beat.snippet_id or beat.snippet_id not in loaded:
                raise ValueError(
                    f"[{lesson.key}] Beat #{idx} references unknown snippet_id '{beat.snippet_id}'"
                )
            snip_loaded = loaded[beat.snippet_id]
            snip_spec = snip_loaded.spec
            for ln in beat.highlight_lines:
                if ln < snip_spec.start_line or ln > snip_spec.end_line:
                    raise ValueError(
                        f"[{lesson.key}] Beat #{idx} highlight line {ln} outside snippet "
                        f"'{beat.snippet_id}' ({snip_spec.start_line}..{snip_spec.end_line})"
                    )
            verify_narration_line_refs(beat, snip_loaded, idx, lesson.key)
            if lesson.require_deep_notes:
                if not beat.why_note.strip() or not beat.pitfall_note.strip():
                    raise ValueError(
                        f"[{lesson.key}] Beat #{idx} ('{beat.heading}') must provide both "
                        "why_note and pitfall_note when require_deep_notes=True."
                    )
        elif beat.kind == "trace":
            if not beat.trace_steps:
                raise ValueError(f"[{lesson.key}] Trace beat #{idx} must declare at least one trace_step.")
            if lesson.require_deep_notes and not beat.why_note.strip():
                raise ValueError(
                    f"[{lesson.key}] Trace beat #{idx} ('{beat.heading}') must provide why_note "
                    "when require_deep_notes=True."
                )
        elif beat.kind == "qa":
            if not beat.qa_items:
                raise ValueError(f"[{lesson.key}] QA beat #{idx} ('{beat.heading}') must declare at least one qa_item.")
            for q_idx, (q_text, a_text) in enumerate(beat.qa_items):
                if not q_text.strip() or not a_text.strip():
                    raise ValueError(
                        f"[{lesson.key}] QA beat #{idx} item #{q_idx} must have non-empty question and answer."
                    )

    if lesson.require_full_task_coverage:
        covered_tasks = {
            t_idx
            for beat in lesson.beats
            if beat.kind in ("code", "trace")
            for t_idx in beat.active_task_indices
        }
        missing_tasks = [i for i in range(len(lesson.tasks)) if i not in covered_tasks]
        if missing_tasks:
            missing_names = [f"#{i + 1} ({lesson.tasks[i][0]})" for i in missing_tasks]
            raise ValueError(
                f"[{lesson.key}] Tasks missing code/trace beat coverage: {', '.join(missing_names)}"
            )
    return loaded


def select_code_window(
    loaded: LoadedSnippet,
    highlight_lines: Sequence[int],
    max_lines: int = MAX_VISIBLE_CODE_LINES,
) -> tuple[int, int]:
    """Choose a contiguous 1-based line window keeping highlighted lines comfortably centered.

    Args:
        loaded: Loaded code snippet with start/end bounds.
        highlight_lines: Real 1-based line numbers currently explained.
        max_lines: Maximum lines allowed inside the 1080p code pane.

    Returns:
        Tuple ``(win_start, win_end)`` in 1-based file line coordinates.
    """
    s_start = loaded.spec.start_line
    s_end = loaded.spec.end_line
    total = s_end - s_start + 1
    if total <= max_lines:
        return s_start, s_end

    if highlight_lines:
        focus_min = min(highlight_lines)
        focus_max = max(highlight_lines)
        focus_span = focus_max - focus_min + 1
        if focus_span >= max_lines:
            return focus_min, focus_min + max_lines - 1
        center = (focus_min + focus_max) // 2
        half = max_lines // 2
        win_start = max(s_start, center - half)
        win_end = win_start + max_lines - 1
        if win_end > s_end:
            win_end = s_end
            win_start = max(s_start, win_end - max_lines + 1)
        return win_start, win_end

    return s_start, s_start + max_lines - 1


def _pygments_css() -> str:
    """Return dark-editor syntax token colors tuned for high readability on 1080p video."""
    return """
    .code-text { color: #e6ece9; }
    .k, .kd, .kn, .kp, .kr, .kt, .ow { color: #93c5fd; font-weight: 600; }
    .kc { color: #fca5a5; font-weight: 600; }
    .s, .s1, .s2, .sa, .sb, .sc, .sd, .se, .sh, .si, .sr, .ss, .sx { color: #a7f3d0; }
    .c, .c1, .cm, .cp, .cpf, .cs, .ch { color: #8da199; font-style: italic; }
    .nf, .fm, .nx { color: #fde68a; }
    .nc { color: #fdba74; font-weight: 600; }
    .ne { color: #fda4af; font-weight: 600; }
    .nb, .bp { color: #c4b5fd; }
    .mi, .mf, .mh, .mo, .il, .m, .mb { color: #f9a8d4; }
    .o { color: #cbd5e1; }
    .p { color: #a8b7b2; }
    .nd { color: #f59e0b; font-weight: 600; }
    .na { color: #fde68a; }
    .nt { color: #93c5fd; }
    .nn, .no, .ni, .nl, .n, .nv, .vc, .vi, .vg, .vm { color: #e6ece9; }
    .err { color: #fca5a5; }
    """


def _build_diagram_svg(
    nodes: Sequence[DiagramNode],
    edges: Sequence[DiagramEdge],
    accent_color: str,
    active_node_id: Optional[str] = None,
) -> str:
    """Render a clean horizontal architecture flow SVG fitting the overview stage."""
    count = max(1, len(nodes))
    svg_w = 1720
    svg_h = 236
    gap = 96
    box_w = min(250, int((svg_w - 80 - (count - 1) * gap) / count))
    box_h = 128
    total_w = count * box_w + (count - 1) * gap
    start_x = (svg_w - total_w) // 2
    y = 58

    layer_fills = {
        "client": "#1e3a34",
        "api": "#1f3247",
        "service": "#283618",
        "data": "#3b2c1a",
        "ml": "#2e2445",
        "external": "#2b2f36",
    }

    positions: dict[str, tuple[int, int]] = {}
    parts = [
        f'<svg viewBox="0 0 {svg_w} {svg_h}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">',
        "<defs>",
        f'<marker id="arrow" markerWidth="11" markerHeight="11" refX="9" refY="5.5" orient="auto">'
        f'<path d="M0,1 L10,5.5 L0,10 z" fill="{accent_color}"/></marker>',
        "</defs>",
    ]

    for idx, node in enumerate(nodes):
        x = start_x + idx * (box_w + gap)
        positions[node.id] = (x, y)

    for edge in edges:
        if edge.src not in positions or edge.dst not in positions:
            continue
        sx, sy = positions[edge.src]
        dx, dy = positions[edge.dst]
        if dx >= sx:
            x1, y1 = sx + box_w + 2, sy + box_h // 2
            x2, y2 = dx - 4, dy + box_h // 2
        else:
            x1, y1 = sx - 2, sy + box_h // 2
            x2, y2 = dx + box_w + 4, dy + box_h // 2
        parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{accent_color}" stroke-width="3.5" marker-end="url(#arrow)" opacity="0.92"/>'
        )
        if edge.label:
            mx = (x1 + x2) // 2
            my = y1 - 22
            pill_w = max(56, len(edge.label) * 9 + 18)
            parts.append(
                f'<rect x="{mx - pill_w // 2}" y="{my - 15}" width="{pill_w}" height="24" rx="12" '
                f'fill="#fffdf9" stroke="{accent_color}" stroke-width="1.2" opacity="0.96"/>'
                f'<text x="{mx}" y="{my + 1}" text-anchor="middle" fill="#17211e" '
                f'font-size="13.5" font-weight="700" font-family="Segoe UI, sans-serif">'
                f'{html.escape(edge.label)}</text>'
            )

    for idx, node in enumerate(nodes):
        x, ny = positions[node.id]
        is_active = active_node_id is not None and node.id == active_node_id
        fill = accent_color if is_active else layer_fills.get(node.layer, "#1e3a34")
        stroke = "#f59e0b" if is_active else "rgba(255,255,255,0.2)"
        stroke_w = "5" if is_active else "1.5"
        badge_num = f"{idx + 1}"
        parts.append(
            f'<g>'
            f'<rect x="{x}" y="{ny}" width="{box_w}" height="{box_h}" rx="20" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_w}"/>'
            f'<circle cx="{x + 28}" cy="{ny + 28}" r="14" fill="rgba(255,255,255,0.18)"/>'
            f'<text x="{x + 28}" y="{ny + 33}" text-anchor="middle" fill="#ffffff" '
            f'font-size="15" font-weight="700" font-family="Segoe UI, sans-serif">{badge_num}</text>'
            f'<text x="{x + box_w // 2}" y="{ny + 68}" text-anchor="middle" fill="#ffffff" '
            f'font-size="21" font-weight="800" font-family="Segoe UI, sans-serif">'
            f'{html.escape(node.label)}</text>'
            f'<text x="{x + box_w // 2}" y="{ny + 98}" text-anchor="middle" fill="rgba(255,255,255,0.86)" '
            f'font-size="15" font-weight="500" font-family="Segoe UI, sans-serif">'
            f'{html.escape(node.sublabel)}</text>'
            f'</g>'
        )

    parts.append("</svg>")
    return "".join(parts)


def _teacher_avatar_svg(accent_color: str) -> str:
    """Minimal geometric teacher avatar icon for the explanation board header."""
    return (
        f'<svg width="46" height="46" viewBox="0 0 46 46" xmlns="http://www.w3.org/2000/svg">'
        f'<circle cx="23" cy="23" r="22" fill="{accent_color}" stroke="rgba(255,255,255,0.35)" stroke-width="2"/>'
        f'<circle cx="23" cy="17.5" r="6.5" fill="#f7efe2"/>'
        f'<path d="M12,35.5 C12.8,28.5 17.5,25.5 23,25.5 C28.5,25.5 33.2,28.5 34,35.5" fill="#f7efe2"/>'
        f'<path d="M16,15.5 C16.5,10 29.5,10 30,15.5 C27,13.5 19,13.5 16,15.5 Z" fill="#1b2623"/>'
        f'</svg>'
    )


def _step_index_for_kind(kind: str) -> int:
    """Map slide kind to top 4-step breadcrumb index."""
    if kind == "title":
        return 0
    if kind == "tasks":
        return 1
    if kind == "overview":
        return 2
    if kind in ("code", "trace"):
        return 3
    return 4


def _render_task_tag_strip(lesson: MemberLesson, active_task_indices: Sequence[int]) -> str:
    """Render compact task-coverage pills linking a code/trace slide back to the assignment doc."""
    if not active_task_indices:
        return ""
    pills = []
    for t_idx in active_task_indices:
        if 0 <= t_idx < len(lesson.tasks):
            title = html.escape(lesson.tasks[t_idx][0])
            pills.append(f'<span class="task-pill">CÔNG VIỆC #{t_idx + 1:02d} · {title}</span>')
    if not pills:
        return ""
    return f'<div class="task-tag-strip">{"".join(pills)}</div>'


def _render_board_html(beat: Beat, accent_color: str) -> str:
    """Render the right-hand mentor board with optional 'why', 'pitfall', and I/O cards."""
    title = html.escape(beat.board_title or "Phân tích cốt lõi")
    badge_html = (
        f'<span class="line-pill">{html.escape(beat.badge)}</span>' if beat.badge else ""
    )
    compact_cls = " compact" if (beat.why_note or beat.pitfall_note) else ""
    points_html = (
        f'<ul class="board-points{compact_cls}">'
        + "".join(
            f'<li><span class="dot"></span><span>{html.escape(p)}</span></li>'
            for p in beat.board_points
        )
        + "</ul>"
        if beat.board_points
        else ""
    )
    why_html = ""
    if beat.why_note:
        why_html = (
            '<div class="why-card">'
            '<div class="why-label">VÌ SAO PHẢI VIẾT THẾ NÀY?</div>'
            f'<div class="note-body">{html.escape(beat.why_note)}</div>'
            "</div>"
        )
    pitfall_html = ""
    if beat.pitfall_note:
        pitfall_html = (
            '<div class="pitfall-card">'
            '<div class="pitfall-label">NẾU BỎ / VIẾT SAI THÌ SAO?</div>'
            f'<div class="note-body">{html.escape(beat.pitfall_note)}</div>'
            "</div>"
        )
    io_html = ""
    if beat.io_example:
        io_html = (
            '<div class="io-card">'
            '<div class="io-label">CHẠY THỬ INPUT → OUTPUT</div>'
            f'<div class="io-body">{html.escape(beat.io_example)}</div>'
            "</div>"
        )
    return (
        f'<aside class="teacher-board{compact_cls}">'
        '<div class="board-head">'
        f"{_teacher_avatar_svg(accent_color)}"
        '<div class="board-head-text">'
        '<div class="board-eyebrow">NGƯỜI HƯỚNG DẪN</div>'
        f'<div class="board-title">{title}</div>'
        "</div>"
        f"{badge_html}"
        "</div>"
        f"{why_html}"
        f"{pitfall_html}"
        f"{points_html}"
        f"{io_html}"
        "</aside>"
    )


def render_slide_html(
    lesson: MemberLesson,
    beat: Beat,
    beat_index: int,
    total_beats: int,
    loaded_snippets: dict[str, LoadedSnippet],
) -> str:
    """Build complete self-contained HTML for a single 1920x1080 lecture slide.

    Args:
        lesson: Member lesson metadata.
        beat: Current narrated beat to display.
        beat_index: Zero-based index inside ``lesson.beats``.
        total_beats: Total beat count for progress bar calculation.
        loaded_snippets: Pre-highlighted code snippets keyed by ``snippet_id``.

    Returns:
        Full HTML document string ready for Playwright screenshot capture.
    """
    progress_pct = round(((beat_index + 1) / max(1, total_beats)) * 100.0, 2)
    step_idx = _step_index_for_kind(beat.kind)
    subtitle_text = html.escape(beat.subtitle or beat.narration)

    steps = (
        (1, "Công việc"),
        (2, "Tổng quan"),
        (3, "Code & Trace"),
        (4, "Hỏi đáp & Kết"),
    )
    breadcrumb_html = "".join(
        f'<div class="crumb {"active" if s_num == step_idx else ("done" if s_num < step_idx else "")}">'
        f'<span class="crumb-num">{s_num}</span><span>{label}</span></div>'
        for s_num, label in steps
    )

    if beat.kind == "title":
        tags_html = "".join(f'<span class="meta-chip">{html.escape(t)}</span>' for t in lesson.tags)
        body_html = f"""
        <div class="title-stage">
          <div class="title-left">
            <div class="ep-badge">BÀI GIẢNG CODE · TẬP {lesson.episode_number:02d} / 05</div>
            <h1 class="hero-name">{html.escape(lesson.member_name)}</h1>
            <div class="hero-role">{html.escape(lesson.role_title)}</div>
            <p class="hero-desc">{html.escape(beat.subheading)}</p>
            <div class="meta-chips">{tags_html}</div>
          </div>
          <div class="title-right">
            <div class="roadmap-card">
              <div class="roadmap-head">{_teacher_avatar_svg(lesson.accent_color)}<span>LỘ TRÌNH BÀI GIẢNG</span></div>
              <div class="roadmap-item"><span>01</span><div><strong>Danh sách công việc</strong><p>Toàn bộ đầu mục theo file phân công PTC1</p></div></div>
              <div class="roadmap-item"><span>02</span><div><strong>Tổng quan kiến trúc</strong><p>Luồng xử lý &amp; bản đồ các file chính</p></div></div>
              <div class="roadmap-item"><span>03</span><div><strong>Phân tích code &amp; chạy tay</strong><p>Giải thích vì sao, phản ví dụ lỗi &amp; trace giá trị từng bước</p></div></div>
              <div class="roadmap-item"><span>04</span><div><strong>Câu hỏi ví dụ &amp; tổng kết</strong><p>Hỏi đáp bảo vệ đọc riêng từng câu &amp; điểm nhấn kỹ thuật</p></div></div>
            </div>
          </div>
        </div>
        """
    elif beat.kind == "tasks":
        task_cards = []
        active_set = set(beat.active_task_indices)
        has_focus = bool(active_set)
        for idx, (cat, desc) in enumerate(lesson.tasks):
            cls = "task-card"
            if idx in active_set:
                cls += " focused"
            elif has_focus:
                cls += " dimmed"
            task_cards.append(
                f'<div class="{cls}">'
                f'<div class="task-num">{idx + 1:02d}</div>'
                f'<div class="task-content"><div class="task-cat">{html.escape(cat)}</div>'
                f'<div class="task-desc">{html.escape(desc)}</div></div>'
                f'</div>'
            )
        cols = 2 if len(lesson.tasks) <= 10 else 3
        body_html = f"""
        <div class="section-head">
          <h2>{html.escape(beat.heading)}</h2>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="tasks-grid cols-{cols}">{''.join(task_cards)}</div>
        """
    elif beat.kind == "overview":
        diagram_svg = _build_diagram_svg(
            lesson.diagram_nodes,
            lesson.diagram_edges,
            lesson.accent_color,
            active_node_id=beat.active_node_id,
        )
        filemap_dense_cls = " dense" if len(lesson.file_map) > 10 else ""
        rows_html = "".join(
            f'<tr><td class="mono">{html.escape(item.path)}</td>'
            f'<td>{html.escape(item.role)}</td>'
            f'<td><span class="layer-pill">{html.escape(item.layer.upper())}</span></td></tr>'
            for item in lesson.file_map
        )
        body_html = f"""
        <div class="section-head compact">
          <h2>{html.escape(beat.heading)}</h2>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="overview-stage">
          <div class="diagram-card">{diagram_svg}</div>
          <div class="overview-bottom">
            <div class="filemap-card{filemap_dense_cls}">
              <div class="card-label">BẢN ĐỒ FILE CỐT LÕI ({len(lesson.file_map)} FILE)</div>
              <table class="filemap-table{filemap_dense_cls}">
                <thead><tr><th>Đường dẫn file</th><th>Vai trò chính</th><th>Tầng</th></tr></thead>
                <tbody>{rows_html}</tbody>
              </table>
            </div>
            {_render_board_html(beat, lesson.accent_color)}
          </div>
        </div>
        """
    elif beat.kind == "code":
        assert beat.snippet_id is not None
        loaded = loaded_snippets[beat.snippet_id]
        win_start, win_end = select_code_window(loaded, beat.highlight_lines)
        hl_set = set(beat.highlight_lines)
        code_rows = []
        for abs_ln in range(win_start, win_end + 1):
            rel_idx = abs_ln - loaded.spec.start_line
            line_html = loaded.html_lines[rel_idx]
            is_hl = abs_ln in hl_set
            row_cls = "code-line active" if is_hl else ("code-line dim" if hl_set else "code-line")
            code_rows.append(
                f'<div class="{row_cls}">'
                f'<span class="ln">{abs_ln:>4}</span>'
                f'<span class="code-text">{line_html}</span>'
                f'</div>'
            )
        range_label = (
            f"Dòng {win_start}–{win_end} / {loaded.spec.start_line}–{loaded.spec.end_line}"
            if (win_start != loaded.spec.start_line or win_end != loaded.spec.end_line)
            else f"Dòng {loaded.spec.start_line}–{loaded.spec.end_line}"
        )
        task_strip = _render_task_tag_strip(lesson, beat.active_task_indices)
        body_html = f"""
        <div class="section-head compact">
          <div class="head-top-row">
            <h2>{html.escape(beat.heading)}</h2>
            {task_strip}
          </div>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="code-stage">
          <section class="editor-card">
            <div class="editor-topbar">
              <div class="dots"><span></span><span></span><span></span></div>
              <div class="editor-path">{html.escape(loaded.spec.file_path)}</div>
              <div class="editor-meta">{html.escape(loaded.spec.language.upper())} · {html.escape(range_label)}</div>
            </div>
            <div class="editor-body">{''.join(code_rows)}</div>
          </section>
          {_render_board_html(beat, lesson.accent_color)}
        </div>
        """
    elif beat.kind == "trace":
        in_html = (
            f'<div class="trace-banner trace-in"><span class="trace-tag">INPUT BAN ĐẦU</span>'
            f'<span class="trace-banner-val">{html.escape(beat.trace_input)}</span></div>'
            if beat.trace_input
            else ""
        )
        out_html = (
            f'<div class="trace-banner trace-out"><span class="trace-tag">KẾT QUẢ CUỐI</span>'
            f'<span class="trace-banner-val">{html.escape(beat.trace_output)}</span></div>'
            if beat.trace_output
            else ""
        )
        step_cards = []
        for s_idx, (s_label, s_val, s_desc) in enumerate(beat.trace_steps, start=1):
            step_cards.append(
                f'<div class="trace-step">'
                f'<div class="trace-num">{s_idx:02d}</div>'
                f'<div class="trace-content">'
                f'<div class="trace-step-head"><span class="trace-step-label">{html.escape(s_label)}</span>'
                f'<span class="trace-step-val">{html.escape(s_val)}</span></div>'
                f'<div class="trace-step-desc">{html.escape(s_desc)}</div>'
                f'</div></div>'
            )
        task_strip = _render_task_tag_strip(lesson, beat.active_task_indices)
        body_html = f"""
        <div class="section-head compact">
          <div class="head-top-row">
            <h2>{html.escape(beat.heading)}</h2>
            {task_strip}
          </div>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="trace-stage">
          <section class="trace-panel">
            <div class="card-label">CHẠY TAY TỪNG BƯỚC (STEP-BY-STEP TRACE)</div>
            {in_html}
            <div class="trace-list">{''.join(step_cards)}</div>
            {out_html}
          </section>
          {_render_board_html(beat, lesson.accent_color)}
        </div>
        """
    elif beat.kind == "qa":
        qa_cards = []
        for q_idx, (q_text, a_text) in enumerate(beat.qa_items, start=1):
            qa_cards.append(
                f'<article class="qa-focus-card">'
                f'<div class="qa-focus-head"><span class="qa-focus-badge">CÂU HỎI {q_idx:02d}</span>'
                f'<h3>{html.escape(q_text)}</h3></div>'
                f'<div class="qa-focus-answer"><strong>Hướng trả lời chuẩn:</strong> {html.escape(a_text)}</div>'
                f'</article>'
            )
        body_html = f"""
        <div class="section-head compact">
          <h2>{html.escape(beat.heading)}</h2>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="qa-stage">
          <section class="qa-panel">
            <div class="card-label">CÂU HỎI VÍ DỤ &amp; PHẢN BIỆN HỘI ĐỒNG</div>
            <div class="qa-focus-list">{''.join(qa_cards)}</div>
          </section>
          {_render_board_html(beat, lesson.accent_color)}
        </div>
        """
    else:
        summary_html = "".join(
            f'<li><span class="check">✓</span><span>{html.escape(pt)}</span></li>'
            for pt in lesson.summary_points
        )
        qa_html = "".join(
            f'<div class="qa-card">'
            f'<div class="qa-q">Hỏi {idx + 1}: {html.escape(q)}</div>'
            f'<div class="qa-a"><strong>Gợi ý trả lời:</strong> {html.escape(a)}</div>'
            f'</div>'
            for idx, (q, a) in enumerate(lesson.defense_qa)
        )
        body_html = f"""
        <div class="section-head">
          <h2>{html.escape(beat.heading)}</h2>
          <p>{html.escape(beat.subheading)}</p>
        </div>
        <div class="summary-stage">
          <div class="summary-left">
            <div class="card-label">ĐIỂM CẦN NHỚ KHI BẢO VỆ</div>
            <ul class="summary-list">{summary_html}</ul>
            <div class="outro-note">
              {_teacher_avatar_svg(lesson.accent_color)}
              <span>Hoàn thành Tập {lesson.episode_number:02d}/05 · {html.escape(lesson.member_name)} — {html.escape(lesson.role_title)}</span>
            </div>
          </div>
          <div class="summary-right">
            <div class="card-label">CÂU HỎI HỘI ĐỒNG HAY HỎI</div>
            {qa_html}
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  :root {{
    --bg: #f4efe6;
    --surface: #fffdf9;
    --pine: #0f2922;
    --ink: #17211e;
    --muted: #4b5a55;
    --border: #d9d1c2;
    --accent: {lesson.accent_color};
    --editor: #101916;
  }}
  html, body {{
    width: {FRAME_WIDTH}px;
    height: {FRAME_HEIGHT}px;
    overflow: hidden;
    background: var(--bg);
    color: var(--ink);
    font-family: "Segoe UI", Tahoma, Arial, sans-serif;
  }}
  body {{
    display: flex;
    flex-direction: column;
    background-image:
      radial-gradient(rgba(15,41,34,0.045) 1px, transparent 1px);
    background-size: 26px 26px;
  }}
  .topbar {{
    height: 70px;
    padding: 0 42px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: var(--pine);
    color: #f4efe6;
    flex-shrink: 0;
    position: relative;
  }}
  .brand {{ display: flex; align-items: center; gap: 14px; }}
  .brand-mark {{
    background: var(--accent);
    color: #fff;
    font-weight: 800;
    font-size: 16px;
    letter-spacing: 0.08em;
    padding: 6px 12px;
    border-radius: 8px;
  }}
  .brand-text {{ font-size: 17px; font-weight: 700; }}
  .brand-sub {{ font-size: 13px; color: rgba(244,239,230,0.72); }}
  .crumbs {{ display: flex; gap: 10px; }}
  .crumb {{
    display: flex; align-items: center; gap: 8px;
    font-size: 13px; font-weight: 600;
    padding: 6px 12px; border-radius: 999px;
    color: rgba(244,239,230,0.58);
    border: 1px solid rgba(255,255,255,0.14);
  }}
  .crumb-num {{
    width: 20px; height: 20px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 11px; background: rgba(255,255,255,0.14);
  }}
  .crumb.active {{
    color: #ffffff;
    background: var(--accent);
    border-color: rgba(255,255,255,0.28);
  }}
  .crumb.done {{ color: #a7f3d0; border-color: rgba(167,243,208,0.4); }}
  .progress-track {{
    position: absolute; left: 0; right: 0; bottom: 0; height: 4px;
    background: rgba(255,255,255,0.12);
  }}
  .progress-fill {{ height: 100%; width: {progress_pct}%; background: #f59e0b; }}

  .stage {{
    flex: 1;
    padding: 24px 42px 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    min-height: 0;
  }}

  .section-head {{ margin-bottom: 14px; flex-shrink: 0; }}
  .section-head h2 {{ font-size: 29px; font-weight: 800; color: var(--pine); line-height: 1.18; }}
  .section-head p {{ font-size: 16px; color: var(--muted); margin-top: 4px; }}
  .section-head.compact {{ margin-bottom: 12px; }}
  .section-head.compact h2 {{ font-size: 24px; }}
  .section-head.compact p {{ font-size: 14.2px; }}
  .head-top-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
  }}
  .head-top-row h2 {{ flex: 1; min-width: 0; }}
  .task-tag-strip {{
    display: flex; flex-wrap: nowrap; gap: 8px; flex-shrink: 0;
  }}
  .task-pill {{
    background: #fff3d6; color: #7c3f00; border: 1.5px solid #e6b85c;
    border-radius: 999px; padding: 4px 11px; font-size: 11.5px; font-weight: 800;
    letter-spacing: 0.03em; white-space: nowrap;
  }}

  /* Title stage */
  .title-stage {{
    flex: 1; display: grid; grid-template-columns: 1.18fr 0.82fr; gap: 40px; align-items: center;
  }}
  .ep-badge {{
    display: inline-block; padding: 7px 14px; border-radius: 999px;
    background: var(--pine); color: #f59e0b; font-size: 14px; font-weight: 700;
    letter-spacing: 0.08em; margin-bottom: 18px;
  }}
  .hero-name {{ font-size: 64px; font-weight: 900; color: var(--pine); line-height: 1.05; }}
  .hero-role {{ font-size: 28px; font-weight: 700; color: var(--accent); margin-top: 10px; }}
  .hero-desc {{ font-size: 21px; color: var(--muted); line-height: 1.5; margin-top: 20px; max-width: 780px; }}
  .meta-chips {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }}
  .meta-chip {{
    background: var(--surface); border: 1.5px solid var(--border);
    padding: 8px 16px; border-radius: 10px; font-size: 15px; font-weight: 600; color: var(--pine);
  }}
  .roadmap-card {{
    background: var(--pine); color: #f4efe6; border-radius: 22px; padding: 30px;
    box-shadow: 0 18px 40px rgba(15,41,34,0.16);
  }}
  .roadmap-head {{
    display: flex; align-items: center; gap: 14px; font-weight: 800; letter-spacing: 0.08em;
    font-size: 15px; color: #f59e0b; margin-bottom: 20px;
  }}
  .roadmap-item {{
    display: flex; gap: 16px; padding: 14px 0;
    border-top: 1px solid rgba(255,255,255,0.12);
  }}
  .roadmap-item span {{
    font-family: "Cascadia Code", Consolas, monospace;
    color: #f59e0b; font-weight: 700; font-size: 18px; padding-top: 2px;
  }}
  .roadmap-item strong {{ font-size: 19px; display: block; }}
  .roadmap-item p {{ font-size: 14.5px; color: rgba(244,239,230,0.75); margin-top: 3px; }}

  /* Tasks stage */
  .tasks-grid {{
    flex: 1; display: grid; gap: 12px; align-content: start; overflow: hidden;
  }}
  .tasks-grid.cols-2 {{ grid-template-columns: repeat(2, 1fr); }}
  .tasks-grid.cols-3 {{ grid-template-columns: repeat(3, 1fr); }}
  .task-card {{
    display: flex; gap: 12px; padding: 13px 15px;
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 14px;
    align-items: flex-start;
  }}
  .task-card.focused {{
    border-color: var(--accent);
    background: #fff9ee;
    box-shadow: 0 0 0 2px rgba(245,158,11,0.25);
  }}
  .task-card.dimmed {{ opacity: 0.56; }}
  .task-num {{
    flex-shrink: 0; width: 32px; height: 32px; border-radius: 9px;
    background: var(--pine); color: #f59e0b;
    display: flex; align-items: center; justify-content: center;
    font-family: "Cascadia Code", Consolas, monospace; font-size: 13px; font-weight: 700;
  }}
  .task-card.focused .task-num {{ background: var(--accent); color: #ffffff; }}
  .task-cat {{ font-size: 15px; font-weight: 800; color: var(--pine); line-height: 1.25; }}
  .task-desc {{ font-size: 12.8px; color: var(--muted); line-height: 1.38; margin-top: 4px; }}

  /* Overview stage */
  .overview-stage {{ flex: 1; display: flex; flex-direction: column; gap: 14px; min-height: 0; }}
  .diagram-card {{
    height: 224px; flex-shrink: 0;
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 18px;
    padding: 6px 16px; display: flex; align-items: center; justify-content: center;
  }}
  .overview-bottom {{
    flex: 1; display: grid; grid-template-columns: 1.32fr 0.68fr; gap: 18px; min-height: 0;
  }}
  .filemap-card {{
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 18px;
    padding: 13px 18px; overflow: hidden;
  }}
  .filemap-card.dense {{ padding: 10px 14px; }}
  .card-label {{
    font-size: 12px; font-weight: 800; letter-spacing: 0.08em;
    color: var(--accent); margin-bottom: 7px;
  }}
  .filemap-table {{ width: 100%; border-collapse: collapse; font-size: 12.6px; }}
  .filemap-table.dense {{ font-size: 11px; }}
  .filemap-table th {{
    text-align: left; padding: 6px 8px; border-bottom: 2px solid var(--border);
    color: var(--pine); font-weight: 800; font-size: 12px;
  }}
  .filemap-table.dense th {{ padding: 3px 6px; font-size: 10.6px; }}
  .filemap-table td {{
    padding: 6px 8px; border-bottom: 1px solid #ece5d8; vertical-align: middle; line-height: 1.24;
  }}
  .filemap-table.dense td {{ padding: 3px 6px; line-height: 1.15; }}
  .filemap-table .mono {{
    font-family: "Cascadia Code", Consolas, monospace; font-size: 11.8px; color: var(--pine); font-weight: 600;
  }}
  .filemap-table.dense .mono {{ font-size: 10.4px; }}
  .layer-pill {{
    display: inline-block; padding: 3px 9px; border-radius: 999px;
    background: #e7efe9; color: var(--pine); font-size: 11px; font-weight: 800;
  }}

  /* Code stage */
  .code-stage {{
    flex: 1; display: grid; grid-template-columns: 1.38fr 0.62fr; gap: 18px; min-height: 0;
  }}
  .editor-card {{
    background: var(--editor); border-radius: 18px; overflow: hidden;
    display: flex; flex-direction: column;
    border: 1.5px solid #243832;
    box-shadow: 0 12px 28px rgba(15,41,34,0.16);
    min-height: 0;
  }}
  .editor-topbar {{
    height: 44px; padding: 0 16px; display: flex; align-items: center; gap: 12px;
    background: #172420; border-bottom: 1px solid #243832; flex-shrink: 0;
  }}
  .dots {{ display: flex; gap: 7px; }}
  .dots span {{ width: 11px; height: 11px; border-radius: 50%; background: #475d55; }}
  .dots span:nth-child(1) {{ background: #ef4444; }}
  .dots span:nth-child(2) {{ background: #f59e0b; }}
  .dots span:nth-child(3) {{ background: #10b981; }}
  .editor-path {{
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 14px; color: #f4efe6; font-weight: 600; flex: 1;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .editor-meta {{
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 12.5px; color: #9db0a8; white-space: nowrap;
  }}
  .editor-body {{
    flex: 1; padding: 10px 0; display: flex; flex-direction: column; justify-content: center;
    overflow: hidden;
  }}
  .code-line {{
    display: flex; align-items: baseline;
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 16.5px; line-height: 1.46;
    padding: 1.5px 16px 1.5px 0;
    border-left: 5px solid transparent;
    white-space: pre;
    overflow: hidden;
  }}
  .code-line.dim {{ opacity: 0.45; }}
  .code-line.active {{
    opacity: 1;
    background: rgba(245,158,11,0.18);
    border-left-color: #f59e0b;
  }}
  .ln {{
    width: 60px; flex-shrink: 0; text-align: right; padding-right: 16px;
    color: #5b7169; user-select: none; font-size: 14px;
  }}
  .code-line.active .ln {{ color: #fbbf24; font-weight: 700; }}
  .code-text {{ flex: 1; overflow: hidden; text-overflow: ellipsis; }}

  /* Teacher / mentor board */
  .teacher-board {{
    background: var(--pine); color: #f4efe6; border-radius: 18px; padding: 18px 20px;
    display: flex; flex-direction: column; gap: 12px; overflow: hidden;
    box-shadow: 0 12px 28px rgba(15,41,34,0.16);
    min-height: 0;
  }}
  .teacher-board.compact {{ gap: 10px; padding: 16px 18px; }}
  .board-head {{ display: flex; align-items: center; gap: 12px; flex-shrink: 0; }}
  .board-head-text {{ flex: 1; min-width: 0; }}
  .board-eyebrow {{ font-size: 11px; letter-spacing: 0.1em; color: #f59e0b; font-weight: 800; }}
  .board-title {{ font-size: 18.5px; font-weight: 800; color: #ffffff; line-height: 1.2; margin-top: 2px; }}
  .line-pill {{
    background: rgba(245,158,11,0.2); border: 1px solid #f59e0b; color: #fde68a;
    padding: 5px 10px; border-radius: 999px; font-family: "Cascadia Code", Consolas, monospace;
    font-size: 12.5px; font-weight: 700; white-space: nowrap;
  }}
  .why-card {{
    background: rgba(16,185,129,0.14); border: 1px solid rgba(52,211,153,0.48);
    border-left: 5px solid #34d399; border-radius: 11px; padding: 10px 13px; flex-shrink: 0;
  }}
  .why-label {{ font-size: 11px; letter-spacing: 0.08em; color: #6ee7b7; font-weight: 800; margin-bottom: 4px; }}
  .pitfall-card {{
    background: rgba(245,158,11,0.14); border: 1px solid rgba(251,191,36,0.48);
    border-left: 5px solid #f59e0b; border-radius: 11px; padding: 10px 13px; flex-shrink: 0;
  }}
  .pitfall-label {{ font-size: 11px; letter-spacing: 0.08em; color: #fde68a; font-weight: 800; margin-bottom: 4px; }}
  .note-body {{ font-size: 14.8px; line-height: 1.4; color: #f8faf9; }}
  .board-points {{
    list-style: none; display: flex; flex-direction: column; gap: 13px;
    font-size: 17px; line-height: 1.44; flex: 1; overflow: hidden;
  }}
  .board-points.compact {{ gap: 8px; font-size: 14.8px; line-height: 1.38; }}
  .board-points li {{ display: flex; gap: 10px; align-items: flex-start; }}
  .board-points .dot {{
    width: 7px; height: 7px; border-radius: 50%; background: #f59e0b;
    flex-shrink: 0; margin-top: 8px;
  }}
  .io-card {{
    background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.16);
    border-radius: 11px; padding: 10px 13px; flex-shrink: 0; margin-top: auto;
  }}
  .io-label {{ font-size: 11px; letter-spacing: 0.08em; color: #a7f3d0; font-weight: 800; margin-bottom: 4px; }}
  .io-body {{
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 12.8px; line-height: 1.42; color: #ffffff;
    white-space: pre-wrap; word-break: break-word;
  }}

  /* Trace stage */
  .trace-stage {{
    flex: 1; display: grid; grid-template-columns: 1.38fr 0.62fr; gap: 18px; min-height: 0;
  }}
  .trace-panel {{
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 18px;
    padding: 16px 20px; display: flex; flex-direction: column; gap: 10px;
    overflow: hidden; min-height: 0;
  }}
  .trace-banner {{
    display: flex; align-items: center; gap: 12px; border-radius: 11px;
    padding: 9px 14px; flex-shrink: 0;
  }}
  .trace-in {{ background: #e8f1ee; border: 1.5px solid #9cc2b6; }}
  .trace-out {{ background: #fef3dc; border: 1.5px solid #f0b84b; }}
  .trace-tag {{
    font-size: 11px; font-weight: 800; letter-spacing: 0.08em;
    padding: 3px 9px; border-radius: 999px; background: var(--pine); color: #fff; white-space: nowrap;
  }}
  .trace-out .trace-tag {{ background: #b45309; }}
  .trace-banner-val {{
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 14px; font-weight: 700; color: var(--pine); line-height: 1.32;
  }}
  .trace-list {{
    flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 9px;
    overflow: hidden; min-height: 0;
  }}
  .trace-step {{
    display: flex; gap: 12px; align-items: flex-start;
    padding: 10px 14px; background: #faf6ee;
    border: 1.5px solid var(--border); border-left: 5px solid var(--accent);
    border-radius: 12px;
  }}
  .trace-num {{
    width: 30px; height: 30px; border-radius: 8px; background: var(--pine); color: #f59e0b;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
    font-family: "Cascadia Code", Consolas, monospace; font-size: 13px; font-weight: 700;
  }}
  .trace-content {{ flex: 1; min-width: 0; }}
  .trace-step-head {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; margin-bottom: 3px; }}
  .trace-step-label {{ font-size: 15px; font-weight: 800; color: var(--pine); }}
  .trace-step-val {{
    font-family: "Cascadia Code", Consolas, monospace; font-size: 13px; font-weight: 700;
    color: var(--accent); background: #fffdf9; border: 1px solid var(--border);
    padding: 2px 8px; border-radius: 6px;
  }}
  .trace-step-desc {{ font-size: 13.8px; color: var(--muted); line-height: 1.36; }}

  /* QA stage */
  .qa-stage {{
    flex: 1; display: grid; grid-template-columns: 1.32fr 0.68fr; gap: 18px; min-height: 0;
  }}
  .qa-panel {{
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 18px;
    padding: 18px 22px; display: flex; flex-direction: column; gap: 12px;
    overflow: hidden; min-height: 0;
  }}
  .qa-focus-list {{
    flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 16px;
    min-height: 0; overflow: hidden;
  }}
  .qa-focus-card {{
    background: #faf6ee; border: 1.5px solid var(--border); border-left: 6px solid var(--accent);
    border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 10px;
  }}
  .qa-focus-head {{ display: flex; flex-direction: column; gap: 6px; }}
  .qa-focus-badge {{
    align-self: flex-start; background: var(--pine); color: #f59e0b;
    padding: 3px 10px; border-radius: 999px; font-size: 11px; font-weight: 800;
    letter-spacing: 0.08em;
  }}
  .qa-focus-head h3 {{
    font-size: 20px; font-weight: 800; color: var(--pine); line-height: 1.28;
  }}
  .qa-focus-answer {{
    font-size: 16.5px; color: var(--ink); line-height: 1.48;
  }}

  /* Summary stage */
  .summary-stage {{
    flex: 1; display: grid; grid-template-columns: 0.95fr 1.05fr; gap: 22px; min-height: 0;
  }}
  .summary-left, .summary-right {{
    background: var(--surface); border: 1.5px solid var(--border); border-radius: 18px;
    padding: 24px 26px; display: flex; flex-direction: column; overflow: hidden;
  }}
  .summary-list {{
    list-style: none; display: flex; flex-direction: column; gap: 16px;
    font-size: 18px; line-height: 1.44; color: var(--ink); flex: 1;
  }}
  .summary-list li {{ display: flex; gap: 12px; align-items: flex-start; }}
  .summary-list .check {{
    width: 28px; height: 28px; border-radius: 50%; background: var(--accent); color: #fff;
    display: inline-flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 15px; flex-shrink: 0; margin-top: 2px;
  }}
  .outro-note {{
    margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--border);
    display: flex; align-items: center; gap: 14px; font-weight: 700; color: var(--pine); font-size: 15.5px;
  }}
  .qa-card {{
    padding: 15px 18px; background: #faf6ee; border-left: 5px solid var(--accent);
    border-radius: 10px; margin-bottom: 14px;
  }}
  .qa-q {{ font-size: 16.5px; font-weight: 800; color: var(--pine); margin-bottom: 6px; line-height: 1.32; }}
  .qa-a {{ font-size: 15px; color: var(--muted); line-height: 1.4; }}

  /* Subtitle bar */
  .subtitle-wrap {{
    height: 136px; padding: 6px 42px 14px; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
  }}
  .subtitle-bar {{
    width: 100%; height: 100%;
    background: #10201b; color: #fdfaf3;
    border-radius: 14px; padding: 8px 24px;
    display: flex; align-items: center; justify-content: center; text-align: center;
    font-size: 16.5px; font-weight: 600; line-height: 1.32;
    border: 1.5px solid rgba(245,158,11,0.35);
    overflow: hidden;
  }}
  {_pygments_css()}
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark">PTC1</div>
      <div>
        <div class="brand-text">{html.escape(lesson.member_name)} · {html.escape(lesson.role_title)}</div>
        <div class="brand-sub">{html.escape(beat.section_label)}</div>
      </div>
    </div>
    <nav class="crumbs">{breadcrumb_html}</nav>
    <div class="progress-track"><div class="progress-fill"></div></div>
  </header>

  <main class="stage" id="stage">
    {body_html}
  </main>

  <footer class="subtitle-wrap">
    <div class="subtitle-bar" id="subtitle-bar">{subtitle_text}</div>
  </footer>
</body>
</html>"""


def _check_dom_overflow(page: Page) -> list[str]:
    """Detect clipped or overflowing text boxes inside the 1920x1080 rendered slide."""
    return page.evaluate(
        """() => {
            const violations = [];
            const check = (sel, label) => {
              const el = document.querySelector(sel);
              if (!el) return;
              if (el.scrollHeight > el.clientHeight + 3) {
                violations.push(`${label} height overflow: ${el.scrollHeight} > ${el.clientHeight}`);
              }
            };
            check('#stage', 'stage');
            check('#subtitle-bar', 'subtitle-bar');
            check('.teacher-board', 'teacher-board');
            check('.editor-body', 'editor-body');
            check('.filemap-card', 'filemap-card');
            check('.trace-panel', 'trace-panel');
            check('.trace-list', 'trace-list');
            check('.qa-panel', 'qa-panel');
            check('.qa-focus-list', 'qa-focus-list');
            check('.why-card', 'why-card');
            check('.pitfall-card', 'pitfall-card');
            check('.io-card', 'io-card');
            check('.summary-left', 'summary-left');
            check('.summary-right', 'summary-right');
            return violations;
        }"""
    )


def probe_media_duration(media_path: Path) -> float:
    """Measure exact duration in seconds of an audio or video file using ``ffprobe``."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {media_path}: {proc.stderr.strip()}")
    try:
        dur = float(proc.stdout.strip())
    except ValueError as exc:
        raise RuntimeError(f"Invalid ffprobe duration for {media_path}: {proc.stdout!r}") from exc
    if dur <= 0:
        raise RuntimeError(f"Media duration must be > 0 for {media_path}, got {dur}")
    return dur


def probe_mp4_contract(mp4_path: Path) -> dict[str, object]:
    """Validate final MP4 has H.264 1920x1080 yuv420p video, AAC audio, and positive duration."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(mp4_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe contract check failed on {mp4_path}: {proc.stderr.strip()}")
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(info.get("format", {}).get("duration", 0.0))

    if not v_stream:
        raise RuntimeError(f"{mp4_path} is missing a video stream.")
    if not a_stream:
        raise RuntimeError(f"{mp4_path} is missing an audio stream.")
    if v_stream.get("codec_name") != "h264":
        raise RuntimeError(f"{mp4_path} expected h264 video, got {v_stream.get('codec_name')}")
    if v_stream.get("pix_fmt") != "yuv420p":
        raise RuntimeError(f"{mp4_path} expected yuv420p, got {v_stream.get('pix_fmt')}")
    if int(v_stream.get("width", 0)) != FRAME_WIDTH or int(v_stream.get("height", 0)) != FRAME_HEIGHT:
        raise RuntimeError(
            f"{mp4_path} expected {FRAME_WIDTH}x{FRAME_HEIGHT}, got "
            f"{v_stream.get('width')}x{v_stream.get('height')}"
        )
    if a_stream.get("codec_name") != "aac":
        raise RuntimeError(f"{mp4_path} expected aac audio, got {a_stream.get('codec_name')}")
    if duration <= 0:
        raise RuntimeError(f"{mp4_path} duration must be > 0, got {duration}")

    return {
        "path": str(mp4_path),
        "width": int(v_stream["width"]),
        "height": int(v_stream["height"]),
        "video_codec": v_stream["codec_name"],
        "pix_fmt": v_stream["pix_fmt"],
        "audio_codec": a_stream["codec_name"],
        "duration_s": round(duration, 2),
        "size_bytes": mp4_path.stat().st_size,
    }


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds as ``HH:MM:SS,mmm`` for SubRip (.srt) files."""
    ms_total = max(0, int(round(seconds * 1000.0)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1_000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def write_srt_file(cues: Sequence[tuple[float, float, str]], srt_path: Path) -> None:
    """Write UTF-8 SubRip (.srt) subtitle cues to disk."""
    blocks = []
    for idx, (start_s, end_s, text) in enumerate(cues, start=1):
        blocks.append(
            f"{idx}\n"
            f"{format_srt_timestamp(start_s)} --> {format_srt_timestamp(end_s)}\n"
            f"{text.strip()}\n"
        )
    srt_path.write_text("\n".join(blocks), encoding="utf-8")


async def _synthesize_one_tts(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    sem: asyncio.Semaphore,
    label: str,
    log: Callable[[str], None] = print,
) -> None:
    """Synthesize a single narration clip via edge-tts with bounded retries."""
    if out_mp3.is_file() and out_mp3.stat().st_size > 200:
        return

    import edge_tts  # Imported lazily so validation works even without TTS installed.

    async with sem:
        last_err: Optional[Exception] = None
        for attempt in range(1, TTS_MAX_RETRIES + 1):
            try:
                tmp_path = out_mp3.with_suffix(".tmp.mp3")
                communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
                await asyncio.wait_for(
                    communicate.save(str(tmp_path)),
                    timeout=TTS_ATTEMPT_TIMEOUT_S,
                )
                if not tmp_path.is_file() or tmp_path.stat().st_size < 200:
                    raise RuntimeError("Generated MP3 is empty.")
                os.replace(tmp_path, out_mp3)
                log(f"  [tts] {label} OK (attempt {attempt})")
                await asyncio.sleep(TTS_PACING_DELAY_S)
                return
            except Exception as exc:
                last_err = exc
                log(f"  [tts] {label} retry {attempt}/{TTS_MAX_RETRIES}: {type(exc).__name__}")
                if attempt < TTS_MAX_RETRIES:
                    await asyncio.sleep(min(8.0, 1.5 * attempt))
        raise RuntimeError(f"TTS failed after {TTS_MAX_RETRIES} retries on {label}: {last_err}") from last_err


def _flush_print(msg: str) -> None:
    """Print progress immediately without stdout buffering."""
    print(msg, flush=True)


def _synthesize_gtts_clip(
    text: str,
    out_mp3: Path,
    tempo: float,
    label: str,
    log: Callable[[str], None] = _flush_print,
) -> None:
    """Synthesize a Vietnamese female narration clip via gTTS and adjust speed with ffmpeg."""
    if out_mp3.is_file() and out_mp3.stat().st_size > 200:
        return

    from gtts import gTTS

    last_err: Optional[Exception] = None
    for attempt in range(1, 4):
        raw_mp3 = out_mp3.with_suffix(".raw.mp3")
        tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
        try:
            gTTS(text=text, lang="vi", slow=False).save(str(raw_mp3))
            if not raw_mp3.is_file() or raw_mp3.stat().st_size < 200:
                raise RuntimeError("Generated gTTS raw MP3 is empty.")
            if abs(tempo - 1.0) > 0.01:
                proc = subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-v",
                        "error",
                        "-i",
                        str(raw_mp3),
                        "-af",
                        f"atempo={tempo:.3f}",
                        "-c:a",
                        "libmp3lame",
                        "-q:a",
                        "4",
                        str(tmp_mp3),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if proc.returncode != 0:
                    raise RuntimeError(f"ffmpeg atempo failed: {proc.stderr.strip()}")
                os.replace(tmp_mp3, out_mp3)
                raw_mp3.unlink(missing_ok=True)
            else:
                os.replace(raw_mp3, out_mp3)
            log(f"  [gtts] {label} OK (attempt {attempt})")
            return
        except Exception as exc:
            last_err = exc
            raw_mp3.unlink(missing_ok=True)
            tmp_mp3.unlink(missing_ok=True)
            log(f"  [gtts] {label} retry {attempt}/3: {type(exc).__name__}")
            if attempt < 3:
                import time

                time.sleep(1.0 * attempt)
    raise RuntimeError(f"gTTS failed after 3 retries on {label}: {last_err}") from last_err


async def synthesize_lesson_audio(
    lesson: MemberLesson,
    voice: str,
    rate: str,
    cache_dir: Path,
    tts_engine: str = DEFAULT_TTS_ENGINE,
    gtts_tempo: float = DEFAULT_GTTS_TEMPO,
    log: Callable[[str], None] = _flush_print,
) -> list[tuple[Path, float]]:
    """Synthesize and cache MP3 clips for every beat of ``lesson``, returning ``(path, dur_s)``."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    if tts_engine == "gtts":
        for idx, beat in enumerate(lesson.beats):
            spoken = beat.tts_text
            digest = hashlib.sha256(
                f"gtts|vi|{gtts_tempo:.2f}|{spoken}".encode("utf-8")
            ).hexdigest()[:20]
            mp3_path = cache_dir / f"gtts_{digest}.mp3"
            paths.append(mp3_path)
            _synthesize_gtts_clip(
                text=spoken,
                out_mp3=mp3_path,
                tempo=gtts_tempo,
                label=f"{lesson.key}#beat{idx}",
                log=log,
            )
        return [(p, probe_media_duration(p)) for p in paths]

    if tts_engine != "edge":
        raise ValueError(f"Unsupported tts_engine: {tts_engine!r} (expected 'edge' or 'gtts')")

    sem = asyncio.Semaphore(TTS_CONCURRENCY)
    tasks = []
    for idx, beat in enumerate(lesson.beats):
        spoken = beat.tts_text
        digest = hashlib.sha256(f"{voice}|{rate}|{spoken}".encode("utf-8")).hexdigest()[:20]
        mp3_path = cache_dir / f"{digest}.mp3"
        paths.append(mp3_path)
        tasks.append(
            _synthesize_one_tts(
                text=spoken,
                voice=voice,
                rate=rate,
                out_mp3=mp3_path,
                sem=sem,
                label=f"{lesson.key}#beat{idx}",
                log=log,
            )
        )

    await asyncio.gather(*tasks)
    return [(p, probe_media_duration(p)) for p in paths]


def _launch_chromium(playwright_obj):
    """Launch installed Chrome/Edge first, falling back to Playwright-bundled Chromium."""
    errors: list[str] = []
    for channel in ("chrome", "msedge", None):
        try:
            if channel is None:
                return playwright_obj.chromium.launch()
            return playwright_obj.chromium.launch(channel=channel)
        except Exception as exc:
            errors.append(f"{channel or 'bundled'}: {exc}")
    raise RuntimeError("No usable Chromium browser found:\n" + "\n".join(errors))


def encode_still_segment(
    png_path: Path,
    mp3_path: Path,
    seg_duration_s: float,
    out_ts_path: Path,
) -> None:
    """Encode a single static 1080p slide image plus narration audio into an MPEG-TS segment."""
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-loop",
        "1",
        "-framerate",
        str(FPS),
        "-i",
        str(png_path),
        "-i",
        str(mp3_path),
        "-vf",
        f"scale={FRAME_WIDTH}:{FRAME_HEIGHT},format=yuv420p",
        "-af",
        "apad",
        "-t",
        f"{seg_duration_s:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-tune",
        "stillimage",
        "-crf",
        "21",
        "-g",
        str(FPS * 2),
        "-keyint_min",
        str(FPS),
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-b:a",
        "128k",
        "-f",
        "mpegts",
        str(out_ts_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg segment encode failed for {out_ts_path.name}: {proc.stderr.strip()}")


def concat_segments_to_mp4(segment_paths: Sequence[Path], out_mp4: Path, work_dir: Path) -> None:
    """Concatenate uniform MPEG-TS segments into a faststart H.264/AAC MP4 atomically."""
    concat_list = work_dir / "concat_list.txt"
    lines = [f"file '{p.as_posix()}'" for p in segment_paths]
    concat_list.write_text("\n".join(lines), encoding="utf-8")

    tmp_mp4 = out_mp4.with_suffix(".tmp.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-c",
        "copy",
        "-bsf:a",
        "aac_adtstoasc",
        "-movflags",
        "+faststart",
        str(tmp_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        if tmp_mp4.exists():
            tmp_mp4.unlink()
        raise RuntimeError(f"ffmpeg concat failed for {out_mp4.name}: {proc.stderr.strip()}")
    probe_mp4_contract(tmp_mp4)
    os.replace(tmp_mp4, out_mp4)


def render_lesson_video(
    lesson: MemberLesson,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    tts_engine: str = DEFAULT_TTS_ENGINE,
    gtts_tempo: float = DEFAULT_GTTS_TEMPO,
    work_root: Optional[Path] = None,
    log: Callable[[str], None] = _flush_print,
) -> dict[str, object]:
    """Validate, synthesize audio, render 1080p slides, encode MP4 + SRT, and verify output."""
    loaded_snippets = validate_and_load_lesson(lesson)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = output_dir / lesson.output_filename
    out_srt = out_mp4.with_suffix(".srt")

    base_tmp = work_root or (Path(tempfile.gettempdir()) / "ptc1_code_walkthrough")
    tts_cache = base_tmp / "tts_cache"
    lesson_work = base_tmp / f"job_{lesson.key}"
    lesson_work.mkdir(parents=True, exist_ok=True)

    engine_desc = f"gTTS vi {gtts_tempo:.2f}x" if tts_engine == "gtts" else f"edge-tts {voice} {rate}"
    log(f"[{lesson.key}] 1/4 Synthesizing {len(lesson.beats)} TTS beats ({engine_desc})...")
    audio_info = asyncio.run(
        synthesize_lesson_audio(
            lesson,
            voice,
            rate,
            tts_cache,
            tts_engine=tts_engine,
            gtts_tempo=gtts_tempo,
            log=log,
        )
    )

    log(f"[{lesson.key}] 2/4 Rendering {len(lesson.beats)} 1080p slides via Playwright...")
    png_paths: list[Path] = []
    overflow_errors: list[str] = []
    with sync_playwright() as p:
        browser = _launch_chromium(p)
        page = browser.new_page(viewport={"width": FRAME_WIDTH, "height": FRAME_HEIGHT})
        try:
            for idx, beat in enumerate(lesson.beats):
                slide_html = render_slide_html(lesson, beat, idx, len(lesson.beats), loaded_snippets)
                page.set_content(slide_html, wait_until="load")
                page.evaluate("() => document.fonts.ready")
                violations = _check_dom_overflow(page)
                if violations:
                    overflow_errors.append(f"beat#{idx} ({beat.heading}): {'; '.join(violations)}")
                png_path = lesson_work / f"slide_{idx:03d}.png"
                page.screenshot(path=str(png_path), type="png")
                png_paths.append(png_path)
        finally:
            browser.close()

    if overflow_errors:
        joined = "\n  - ".join(overflow_errors)
        raise RuntimeError(f"[{lesson.key}] Layout overflow detected:\n  - {joined}")

    log(f"[{lesson.key}] 3/4 Encoding {len(lesson.beats)} segments with ffmpeg...")
    seg_paths: list[Path] = []
    srt_cues: list[tuple[float, float, str]] = []
    jobs: list[tuple[Path, Path, float, Path]] = []
    cursor_s = 0.0
    for idx, (beat, png_path, (mp3_path, audio_dur)) in enumerate(
        zip(lesson.beats, png_paths, audio_info)
    ):
        seg_dur = audio_dur + beat.pause_after_s
        seg_path = lesson_work / f"seg_{idx:03d}.ts"
        seg_paths.append(seg_path)
        jobs.append((png_path, mp3_path, seg_dur, seg_path))
        srt_cues.append((cursor_s, cursor_s + audio_dur, beat.subtitle or beat.narration))
        cursor_s += seg_dur

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(encode_still_segment, *job) for job in jobs]
        for fut in futures:
            fut.result()

    log(f"[{lesson.key}] 4/4 Concatenating MP4 & writing SRT...")
    concat_segments_to_mp4(seg_paths, out_mp4, lesson_work)
    write_srt_file(srt_cues, out_srt)
    report = probe_mp4_contract(out_mp4)
    report["member"] = lesson.key
    report["beats"] = len(lesson.beats)
    report["tts_engine"] = tts_engine
    report["srt_path"] = str(out_srt)
    log(
        f"[{lesson.key}] DONE -> {out_mp4.name} | {report['duration_s']}s | "
        f"{int(report['size_bytes']) / (1024 * 1024):.2f} MB | {len(lesson.beats)} beats"
    )
    return report


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Parse CLI arguments for building one or all member walkthrough videos."""
    parser = argparse.ArgumentParser(description="Build PTC1 line-by-line code walkthrough videos.")
    parser.add_argument(
        "--member",
        choices=["all", "loc", "manh", "tran_thanh", "lan", "hoang_thanh"],
        default="all",
        help="Render a single member video or all five.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate all lesson specs and source line ranges without rendering.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for generated MP4 and SRT files.",
    )
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="edge-tts Vietnamese voice name.")
    parser.add_argument("--rate", default=DEFAULT_RATE, help="edge-tts speech rate (e.g. +5%%).")
    parser.add_argument(
        "--tts-engine",
        choices=["edge", "gtts"],
        default=DEFAULT_TTS_ENGINE,
        help="TTS backend ('edge' for vi-VN-NamMinhNeural, 'gtts' for Google Translate vi).",
    )
    parser.add_argument(
        "--gtts-tempo",
        type=float,
        default=DEFAULT_GTTS_TEMPO,
        help="Playback tempo multiplier applied to gTTS audio via ffmpeg atempo.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point."""
    from scripts.media.walkthrough_lessons import ALL_LESSONS, LESSONS_BY_KEY

    args = parse_args(argv)
    selected = list(ALL_LESSONS) if args.member == "all" else [LESSONS_BY_KEY[args.member]]

    for lesson in selected:
        loaded = validate_and_load_lesson(lesson)
        covered_tasks = {
            t_idx
            for beat in lesson.beats
            if beat.kind in ("code", "trace")
            for t_idx in beat.active_task_indices
        }
        hl_spans = [
            max(b.highlight_lines) - min(b.highlight_lines) + 1
            for b in lesson.beats
            if b.kind == "code" and b.highlight_lines
        ]
        max_hl = max(hl_spans) if hl_spans else 0
        avg_hl = round(sum(hl_spans) / len(hl_spans), 1) if hl_spans else 0.0
        print(
            f"[validate] {lesson.key}: OK ({len(covered_tasks)}/{len(lesson.tasks)} tasks covered, "
            f"{len(loaded)} snippets, {len(lesson.beats)} beats, hl avg={avg_hl}L max={max_hl}L)"
        )

    if args.validate_only:
        return 0

    reports = []
    for lesson in selected:
        reports.append(
            render_lesson_video(
                lesson=lesson,
                output_dir=args.output_dir,
                voice=args.voice,
                rate=args.rate,
                tts_engine=args.tts_engine,
                gtts_tempo=args.gtts_tempo,
            )
        )

    print("\n=== SUMMARY ===")
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
