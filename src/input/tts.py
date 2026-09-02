from __future__ import annotations

import asyncio
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from src.config import load_config


def _tts_config() -> dict:
    return load_config().get("tts", {})


async def _synthesize(text: str, voice: str, rate: str, output_path: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(output_path)


def _play_audio(path: str) -> None:
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["afplay", path], check=False, timeout=90)
        return
    if system == "Windows":
        escaped = path.replace("'", "''")
        script = (
            "Add-Type -AssemblyName presentationCore; "
            "$p = New-Object System.Windows.Media.MediaPlayer; "
            f"$p.Open([uri]'{escaped}'); "
            "$p.Play(); "
            "do { Start-Sleep -Milliseconds 80 } while (-not $p.NaturalDuration.HasTimeSpan); "
            "Start-Sleep -Milliseconds ([int]($p.NaturalDuration.TimeSpan.TotalMilliseconds));"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            check=False,
            timeout=90,
        )
        return

    for cmd in (
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path],
        ["mpv", "--no-video", "--really-quiet", path],
        ["mpg123", "-q", path],
    ):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, check=False, timeout=90)
            return


def speak(text: str) -> None:
    """Synthesize and play speech. Failures are swallowed so UI can stay text-only."""
    cleaned = (text or "").strip()
    if not cleaned:
        return

    cfg = _tts_config()
    if not cfg.get("enabled", True):
        return

    voice = str(cfg.get("voice", "zh-CN-YunxiNeural"))
    rate = str(cfg.get("rate", "+8%"))
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as handle:
            tmp_path = handle.name
        asyncio.run(_synthesize(cleaned, voice, rate, tmp_path))
        _play_audio(tmp_path)
    except Exception:
        return
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)
