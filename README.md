# dupcheck

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10+-388bfd?style=for-the-badge&logo=python)
![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-Passing-2ea043?style=for-the-badge)
![Deps](https://img.shields.io/badge/Dependencies-Zero-6b7280?style=for-the-badge)

**Detect duplicated code blocks across a codebase — catch copy-paste and AI-generated duplicates before they become maintenance debt.**

[🔍 Usage](#usage) · [🚨 CI Mode](#ci-mode) · [⚙️ How It Works](#how-it-works) · [🚀 Quickstart](#quickstart)

</div>

---

## 📖 Overview

Copy-paste is the most reliable source of bugs: a fix lands in one copy, not the other. And AI generations make it worse — models happily emit near-identical function bodies, and no reviewer has time to diff every file against every other file.

`dupcheck` scans any directory for **identical code blocks** (configurable minimum length) appearing in **two or more places** — across files or within one file — and prints every occurrence location.

Zero dependencies. Standard library only. Find duplication *before* it becomes a refactor emergency.

---

## 🚀 Quickstart

```bash
git clone https://github.com/Rituparno-Majumdar/dupcheck.git
cd dupcheck
pip install -e .

# Scan the whole repo, blocks of 5+ identical lines
dupcheck

# Scan specific paths, longer blocks only
dupcheck src/ tests/ --min-lines 8

# Machine-readable output for tooling
dupcheck --json
```

---

## 🚨 CI Mode

```bash
dupcheck src/ --check
```

Exit `1` if any duplicated block is found, `0` otherwise. Wire it into CI to fail
merges that import copy-paste:

```yaml
- name: Fail on duplicated code
  run: pipx run dupcheck src/ --check
```

---

## ⚙️ How It Works

`dupcheck` compares **normalized lines** — trailing whitespace is stripped and
comment-only lines are ignored, so refactored comments don't break a true
match — but indentation and code content must be identical.

- Real duplicate detected ✓
- Sub-blocks of a larger duplicate suppressed ✓
- Hidden dirs (`__pycache__`, `.git`, `node_modules`, `.venv`, …) skipped by default
- Binary files skipped automatically

```
============================================================
  dupcheck — Duplicated Code Block Scanner

  Block 1: 6 lines — 2 occurrence(s)
    src/payments.py:12
    src/ledger.py:31
      | def reconcile(items):
      |     total = 0
      |     for item in items:
      |         total += item.value
      |     return total

  Scanned 24 file(s) — 1 duplicate block(s), 6 duplicated line(s).
```

## ⚖️ Exit Codes

| Code | Meaning |
|------|---------|
| `0` | Clean — no duplicates (or `--check` disabled) |
| `1` | Duplicates found with `--check` |
| `2` | Invalid arguments (e.g. `--min-lines < 2`) |

---

*Part of the [Rituparno Majumdar](https://github.com/Rituparno-Majumdar) daily project pipeline.*