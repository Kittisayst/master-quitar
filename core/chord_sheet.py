import html
from typing import List, Tuple


def build_chord_sheet_text(
    chords: List[Tuple[float, str]],
    subtitles: List[Tuple[float, float, str]],
) -> str:
    """Plain-text chord sheet for TXT export."""
    if not subtitles:
        return "No subtitles available."
    lines = []
    for start, end, text in subtitles:
        line_chords = [c for ts, c in chords if start <= ts < end]
        if line_chords:
            lines.append("  ".join(line_chords))
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip()


def _build_blocks(
    chords: List[Tuple[float, str]],
    subtitles: List[Tuple[float, float, str]],
) -> List[Tuple[str, str]]:
    """Return [(chord_html, lyric_html), ...] pairs."""
    result = []
    for start, end, text in subtitles:
        line_chords = [chord for ts, chord in chords if start <= ts < end]
        chord_html = " &nbsp;&nbsp; ".join(html.escape(c) for c in line_chords)
        result.append((chord_html, html.escape(text)))
    return result


def build_chord_sheet(
    chords: List[Tuple[float, str]],
    subtitles: List[Tuple[float, float, str]],
    font_size: int = 14,
) -> str:
    """HTML chord sheet for the in-app QTextBrowser view (px units)."""
    if not subtitles:
        return "<p><i>No subtitles available.</i></p>"

    chord_size = font_size + 2

    parts = []
    for chord_html, lyric_html in _build_blocks(chords, subtitles):
        block = ""
        if chord_html:
            block += (
                f'<div style="color:#1a5fb4;font-weight:bold;'
                f'font-size:{chord_size}px;letter-spacing:1px">{chord_html}</div>'
            )
        block += f'<div style="font-size:{font_size}px">{lyric_html}</div>'
        parts.append(block)

    body = '<div style="height:10px"></div>'.join(parts)
    return f"""<!DOCTYPE html>
<html><body style="font-family:'Segoe UI',sans-serif;line-height:1.8;padding:12px 16px;color:#1a1a1a">
{body}
</body></html>"""


def build_chord_sheet_pdf(
    chords: List[Tuple[float, str]],
    subtitles: List[Tuple[float, float, str]],
) -> str:
    """HTML chord sheet optimised for A4 PDF (pt units, larger text)."""
    if not subtitles:
        return "<p><i>No subtitles available.</i></p>"

    parts = []
    for chord_html, lyric_html in _build_blocks(chords, subtitles):
        block = ""
        if chord_html:
            block += (
                f'<div style="color:#1a5fb4;font-weight:bold;font-size:14pt;letter-spacing:1px">'
                f'{chord_html}</div>'
            )
        block += f'<div style="font-size:12pt">{lyric_html}</div>'
        parts.append(block)

    body = '<div style="height:8pt"></div>'.join(parts)
    return f"""<!DOCTYPE html>
<html><body style="font-family:'Segoe UI',sans-serif;line-height:1.9;color:#1a1a1a">
{body}
</body></html>"""
