import re
from typing import List, Tuple

_TS_RE = re.compile(r"(\d+:\d{2}:\d{2}[.,]\d+|\d{2}:\d{2}[.,]\d+)")
_TAG_RE = re.compile(r"<[^>]+>")


def _parse_ts(ts: str) -> float:
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return int(parts[0]) * 60 + float(parts[1])


def parse_vtt(path: str) -> List[Tuple[float, float, str]]:
    """Parse a VTT/SRT subtitle file. Returns [(start_sec, end_sec, text), ...]."""
    with open(path, encoding="utf-8", errors="replace") as f:
        content = f.read()

    results: List[Tuple[float, float, str]] = []
    prev_text = ""

    for block in re.split(r"\n\s*\n", content):
        lines = block.strip().splitlines()
        ts_idx = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ts_idx is None:
            continue

        matches = _TS_RE.findall(lines[ts_idx])
        if len(matches) < 2:
            continue

        start, end = _parse_ts(matches[0]), _parse_ts(matches[1])

        text = " ".join(
            _TAG_RE.sub("", line).strip()
            for line in lines[ts_idx + 1:]
            if line.strip() and not re.fullmatch(r"\d+", line.strip())
        ).strip()

        # skip empty or duplicate consecutive cues
        if text and text != prev_text:
            results.append((start, end, text))
            prev_text = text

    return results
