"""Zero-dependency CLI detecting duplicated code blocks across a codebase."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_BINARY_SNIFF = 8192
_MAX_BYTES = 5 * 1024 * 1024
_PREVIEW_LINES = 8
_NOISE_DIRS = {
    "__pycache__",
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "target",
    "vendor",
}


def _is_binary(raw: bytes) -> bool:
    return b"\x00" in raw[:_BINARY_SNIFF]


def _significant_lines(path: Path) -> list[tuple[int, str]]:
    """Return (lineno, normalized_text) for non-empty, non-comment-only lines."""
    try:
        data = path.read_bytes()
    except OSError:
        return []
    if not data or len(data) > _MAX_BYTES or _is_binary(data):
        return []
    try:
        text = data.decode("utf-8", errors="replace")
    except UnicodeDecodeError:
        return []
    sig: list[tuple[int, str]] = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        norm = raw.rstrip()
        if norm and not norm.lstrip().startswith(("#", "//", "/*", "*", "*/")):
            sig.append((idx, norm))
    return sig


def _collect_files(paths: list[str], include_hidden: bool) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            files.append(p)
            continue
        if not p.is_dir():
            continue
        for root, dirs, names in os.walk(p):
            dirs[:] = [
                d
                for d in dirs
                if d not in _NOISE_DIRS and (include_hidden or not d.startswith("."))
            ]
            names = [n for n in names if include_hidden or not n.startswith(".")]
            for name in sorted(names):
                files.append(Path(root) / name)
    return files


def find_duplicates(paths: list[str], min_lines: int, include_hidden: bool):
    """Return (blocks, files) where each block is (content_lines, {file_idx: [line_no]})."""
    files = _collect_files(paths, include_hidden)
    sigs = [_significant_lines(f) for f in files]

    window: dict[tuple[str, ...], list[tuple[int, int]]] = {}
    for fi, sig in enumerate(sigs):
        for si in range(len(sig) - min_lines + 1):
            key = tuple(t for _, t in sig[si : si + min_lines])
            window.setdefault(key, []).append((fi, si))

    raw_blocks: dict[tuple[str, ...], dict[int, set[int]]] = {}
    for key, positions in window.items():
        if len(positions) < 2:
            continue
        for ai in range(len(positions)):
            fa, sa = positions[ai]
            sig_a = sigs[fa]
            for bi in range(ai + 1, len(positions)):
                fb, sb = positions[bi]
                if fa == fb and sa == sb:
                    continue
                sig_b = sigs[fb]
                run = min_lines
                while (
                    sa + run < len(sig_a)
                    and sb + run < len(sig_b)
                    and sig_a[sa + run][1] == sig_b[sb + run][1]
                ):
                    run += 1
                content = tuple(t for _, t in sig_a[sa : sa + run])
                if len(content) < min_lines:
                    continue
                loc = raw_blocks.setdefault(content, {})
                loc.setdefault(fa, set()).add(sig_a[sa][0])
                loc.setdefault(fb, set()).add(sig_b[sb][0])

    def _contained(b_len, b_loc, c_len, c_loc) -> bool:
        """True if every occurrence of block B sits inside an occurrence of block C."""
        if b_len >= c_len:
            return False
        for fi, starts in b_loc.items():
            covered = c_loc.get(fi)
            if not covered:
                return False
            for s_b in starts:
                if not any(s_c <= s_b and s_b + b_len <= s_c + c_len for s_c in covered):
                    return False
        return True

    ordered = sorted(raw_blocks.items(), key=lambda kv: -len(kv[0]))
    kept: list[tuple[tuple[str, ...], dict[int, set[int]]]] = []
    for content, loc in ordered:
        if any(_contained(len(content), loc, len(c), cl) for c, cl in kept):
            continue
        kept.append((content, loc))
    return kept, files


def _render_human(blocks, files: list[Path]) -> str:
    lines = [
        "=" * 60,
        "  dupcheck — Duplicated Code Block Scanner",
        "=" * 60,
    ]
    for i, (content, loc) in enumerate(blocks, start=1):
        total_occ = sum(len(v) for v in loc.values())
        lines.append("")
        lines.append(f"  Block {i}: {len(content)} lines — {total_occ} occurrence(s)")
        for fi in sorted(loc):
            fname = files[fi]
            for lineno in sorted(loc[fi]):
                lines.append(f"    {fname}:{lineno}")
        preview = content[:_PREVIEW_LINES]
        for text in preview:
            lines.append(f"      | {text}")
        if len(content) > _PREVIEW_LINES:
            lines.append(f"      | … ({len(content) - _PREVIEW_LINES} more line(s))")
    dup_lines = sum(len(c) * (sum(len(v) for v in loc.values()) - 1) for c, loc in blocks)
    lines.append("")
    lines.append("=" * 60)
    lines.append(
        f"  Scanned {len(files)} file(s) — {len(blocks)} duplicate block(s), "
        f"{dup_lines} duplicated line(s)."
    )
    return "\n".join(lines)


def _render_json(blocks, files: list[Path]) -> str:
    payload = {
        "blocks": [
            {
                "lines": len(content),
                "occurrences": [
                    {"path": str(files[fi]), "line": lineno}
                    for fi in sorted(loc)
                    for lineno in sorted(loc[fi])
                ],
                "content": list(content),
            }
            for content, loc in blocks
        ],
        "summary": {
            "files": len(files),
            "blocks": len(blocks),
            "duplicated_lines": sum(
                len(c) * (sum(len(v) for v in loc.values()) - 1) for c, loc in blocks
            ),
        },
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dupcheck",
        description="Detect duplicated code blocks across a codebase.",
    )
    parser.add_argument("paths", nargs="*", default=["."], help="files/dirs to scan (default: .)")
    parser.add_argument(
        "--min-lines", type=int, default=5, help="minimum block length (default: 5)"
    )
    parser.add_argument("--json", action="store_true", help="output JSON")
    parser.add_argument("--check", action="store_true", help="exit 1 if any duplicate is found")
    parser.add_argument(
        "--hidden", action="store_true", help="include hidden files and directories"
    )
    parser.add_argument("--version", action="version", version="dupcheck 0.1.0")
    args = parser.parse_args(argv)

    if args.min_lines < 2:
        print("error: --min-lines must be >= 2", file=sys.stderr)
        return 2

    blocks, files = find_duplicates(args.paths, args.min_lines, args.hidden)

    if args.json:
        print(_render_json(blocks, files))
    else:
        print(_render_human(blocks, files))

    if args.check and blocks:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
