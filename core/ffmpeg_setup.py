import os
import shutil


def get_ffmpeg_exe() -> str:
    """
    Return path to ffmpeg executable.
    Priority:
      1. System PATH
      2. Project bin/ (previously downloaded)
      3. Download via imageio-ffmpeg → copy to project bin/
    """
    # 1. System PATH
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    # 2. Project bin/
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bin_dir = os.path.join(project_root, "bin")
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    local_ffmpeg = os.path.join(bin_dir, exe_name)
    if os.path.isfile(local_ffmpeg):
        return local_ffmpeg

    # 3. Download
    import imageio_ffmpeg  # imported late so startup is fast when ffmpeg exists

    downloaded = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(bin_dir, exist_ok=True)
    shutil.copy2(downloaded, local_ffmpeg)
    return local_ffmpeg
