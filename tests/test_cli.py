import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dupcheck.cli import _significant_lines, find_duplicates, main  # noqa: E402


def _write(tmp_path, name, content):
    f = tmp_path / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content)
    return f


FUNC = (
    "def process(items):\n"
    "    total = 0\n"
    "    for item in items:\n"
    "        total += item.value\n"
    "    return total\n"
)


def test_finds_duplicate_across_files(tmp_path):
    _write(tmp_path, "a.py", FUNC + "print('a')\n")
    _write(tmp_path, "b.py", FUNC + "print('b')\n")
    blocks, files = find_duplicates([str(tmp_path)], 5, False)
    assert len(blocks) == 1
    assert len(blocks[0][0]) == 5


def test_unique_code_no_blocks(tmp_path):
    _write(tmp_path, "a.py", "x = 1\ny = 2\nz = 3\n")
    _write(tmp_path, "b.py", "a = 10\nb = 20\nc = 30\n")
    blocks, files = find_duplicates([str(tmp_path)], 5, False)
    assert blocks == []


def test_below_min_lines_ignored(tmp_path):
    _write(tmp_path, "a.py", FUNC)
    _write(tmp_path, "b.py", FUNC)
    blocks, _ = find_duplicates([str(tmp_path)], 6, False)
    assert blocks == []


def test_min_lines_flag(tmp_path):
    _write(tmp_path, "a.py", FUNC)
    _write(tmp_path, "b.py", FUNC)
    blocks, _ = find_duplicates([str(tmp_path)], 4, False)
    assert len(blocks) == 1


def test_same_file_duplicate_detected(tmp_path):
    _write(tmp_path, "a.py", FUNC + "\n" + FUNC)
    blocks, _ = find_duplicates([str(tmp_path)], 5, False)
    assert len(blocks) == 1


def test_no_false_match_on_comment_lines(tmp_path):
    _write(tmp_path, "a.py", "# comment one\nx = 1\n# comment two\n")
    _write(tmp_path, "b.py", "# comment one\nx = 1\n# comment two\n")
    blocks, _ = find_duplicates([str(tmp_path)], 5, False)
    assert blocks == []


def test_longer_block_suppresses_subblock(tmp_path):
    big = FUNC + "return total * 2\nprint(total)\n"
    _write(tmp_path, "a.py", big)
    _write(tmp_path, "b.py", big)
    blocks, _ = find_duplicates([str(tmp_path)], 5, False)
    assert len(blocks) == 1
    assert len(blocks[0][0]) == len(big.splitlines())


def test_hidden_dirs_skipped_by_default(tmp_path):
    hidden = tmp_path / ".vendor"
    hidden.mkdir()
    (hidden / "x.py").write_text(FUNC)
    _write(tmp_path, "src.py", FUNC)
    blocks, files = find_duplicates([str(tmp_path)], 5, False)
    assert blocks == []
    blocks, files = find_duplicates([str(tmp_path)], 5, True)
    assert len(blocks) == 1


def test_binary_skipped(tmp_path):
    _write(tmp_path, "a.py", FUNC)
    _write(tmp_path, "b.py", FUNC)
    (tmp_path / "data.bin").write_bytes(b"\x00\x01" + FUNC.encode() + b"\x00")
    blocks, _ = find_duplicates([str(tmp_path)], 5, False)
    assert len(blocks) == 1
    sig_lines = _significant_lines(tmp_path / "data.bin")
    assert sig_lines == []


def test_main_clean(tmp_path, capsys):
    _write(tmp_path, "a.py", "print('hi')\n")
    code = main([str(tmp_path)])
    assert code == 0
    assert "0 duplicate block(s)" in capsys.readouterr().out


def test_main_json(tmp_path, capsys):
    _write(tmp_path, "a.py", FUNC)
    _write(tmp_path, "b.py", FUNC)
    assert main([str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["blocks"] == 1
    assert len(payload["blocks"][0]["occurrences"]) == 2
    assert payload["blocks"][0]["lines"] == 5


def test_main_check_exit_one(tmp_path):
    _write(tmp_path, "a.py", FUNC)
    _write(tmp_path, "b.py", FUNC)
    assert main([str(tmp_path), "--check"]) == 1


def test_main_check_clean_exit_zero(tmp_path):
    _write(tmp_path, "a.py", "x = 1\n")
    _write(tmp_path, "b.py", "y = 2\n")
    assert main([str(tmp_path), "--check"]) == 0


def test_main_min_lines_invalid(tmp_path, capsys):
    code = main([str(tmp_path), "--min-lines", "1"])
    assert code == 2


def test_significant_lines_skips_comment_only(tmp_path):
    f = _write(tmp_path, "a.py", "# hi\nx = 1 // note\n")
    sig = _significant_lines(f)
    assert len(sig) == 1
    assert sig[0][1] == "x = 1 // note"
