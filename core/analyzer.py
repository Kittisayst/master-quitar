from typing import List, Tuple

import librosa
import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

_CHORD_TEMPLATES: dict[str, np.ndarray] = {}
for _i, _note in enumerate(NOTE_NAMES):
    _major = np.zeros(12)
    _major[[_i % 12, (_i + 4) % 12, (_i + 7) % 12]] = 1.0
    _CHORD_TEMPLATES[_note] = _major / np.linalg.norm(_major)

    _minor = np.zeros(12)
    _minor[[_i % 12, (_i + 3) % 12, (_i + 7) % 12]] = 1.0
    _CHORD_TEMPLATES[f"{_note}m"] = _minor / np.linalg.norm(_minor)

# Krumhansl-Schmuckler key profiles
_MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _detect_key(chroma_mean: np.ndarray) -> str:
    best_key, best_score = "C", -np.inf
    for i, note in enumerate(NOTE_NAMES):
        for profile, suffix in [(_MAJOR_PROFILE, ""), (_MINOR_PROFILE, "m")]:
            score = float(np.corrcoef(chroma_mean, np.roll(profile, i))[0, 1])
            if score > best_score:
                best_score, best_key = score, note + suffix
    return best_key


def analyse_audio(
    audio_path: str, hop_seconds: float = 0.5
) -> Tuple[List[Tuple[float, str]], str]:
    """
    Load audio once and return (chords, key).
    chords: [(timestamp_seconds, chord_name), ...] — only chord-change events.
    key: detected key string, e.g. "F#m" or "C".
    """
    y, sr = librosa.load(audio_path, mono=True)
    hop_length = max(1, int(sr * hop_seconds))
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop_length)
    times = librosa.times_like(chroma, sr=sr, hop_length=hop_length)

    key = _detect_key(chroma.mean(axis=1))

    results: List[Tuple[float, str]] = []
    prev_chord: str | None = None
    for i, frame in enumerate(chroma.T):
        norm = np.linalg.norm(frame)
        if norm < 0.05:
            continue
        frame_norm = frame / norm
        best = max(_CHORD_TEMPLATES, key=lambda c: float(np.dot(frame_norm, _CHORD_TEMPLATES[c])))
        if best != prev_chord:
            results.append((float(times[i]), best))
            prev_chord = best

    return results, key


def detect_chords(audio_path: str, hop_seconds: float = 0.5) -> List[Tuple[float, str]]:
    chords, _ = analyse_audio(audio_path, hop_seconds)
    return chords


def transpose_chord(chord: str, semitones: int) -> str:
    if semitones == 0 or not chord:
        return chord
    root = chord[:2] if len(chord) >= 2 and chord[1] == "#" else chord[0]
    suffix = chord[len(root):]
    if root not in NOTE_NAMES:
        return chord
    return NOTE_NAMES[(NOTE_NAMES.index(root) + semitones) % 12] + suffix


def transpose_chords(chords: List[Tuple[float, str]], semitones: int) -> List[Tuple[float, str]]:
    if semitones == 0:
        return chords
    return [(ts, transpose_chord(chord, semitones)) for ts, chord in chords]


def format_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"
