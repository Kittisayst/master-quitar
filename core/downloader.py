import os
import tempfile
import yt_dlp

from core.ffmpeg_setup import get_ffmpeg_exe


class _SilentLogger:
    """Suppresses all yt-dlp console output including HTTP error messages."""
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def download_audio(url: str, thread=None) -> str:
    """Download audio from a YouTube URL as WAV. Returns the path to the downloaded file.
    Pass a QThread as `thread` to enable mid-download cancellation."""
    ffmpeg_dir = os.path.dirname(get_ffmpeg_exe())
    output_dir = tempfile.mkdtemp(prefix="master_quitar_")
    output_template = os.path.join(output_dir, "%(id)s.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
        "ffmpeg_location": ffmpeg_dir,
        "quiet": True,
        "no_warnings": True,
        "logger": _SilentLogger(),
    }

    if thread is not None:
        def _cancel_hook(d):
            if thread.isInterruptionRequested():
                raise Exception("Cancelled")
        ydl_opts["progress_hooks"] = [_cancel_hook]

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_id = info["id"]

    wav_path = os.path.join(output_dir, f"{video_id}.wav")
    if not os.path.exists(wav_path):
        # yt-dlp may produce a different extension if ffmpeg is unavailable
        for fname in os.listdir(output_dir):
            if fname.startswith(video_id):
                wav_path = os.path.join(output_dir, fname)
                break

    return wav_path


SUBTITLE_LANGS = {
    "Auto (lo → th → en)": ["lo", "th", "en"],
    "ລາວ": ["lo"],
    "ไทย": ["th"],
    "English": ["en"],
}


def download_subtitles(url: str, langs: list[str] | None = None) -> str | None:
    """
    Download subtitles for a YouTube URL.
    langs: priority-ordered list of language codes to try (e.g. ['lo', 'th', 'en']).
    Returns path to the first matching .vtt file, or None if unavailable.
    """
    if langs is None:
        langs = ["lo", "th", "en"]

    output_dir = tempfile.mkdtemp(prefix="master_quitar_subs_")
    output_template = os.path.join(output_dir, "%(id)s.%(ext)s")

    ydl_opts = {
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": langs,
        "subtitlesformat": "vtt",
        "skip_download": True,
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "logger": _SilentLogger(),
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        video_id = info["id"]

    # Return first file matching priority order
    downloaded = os.listdir(output_dir)
    for lang in langs:
        for fname in downloaded:
            if fname.startswith(video_id) and f".{lang}" in fname and fname.endswith(".vtt"):
                return os.path.join(output_dir, fname)

    return None
