import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _find_powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def copy_text(text: str) -> tuple[bool, str]:
    if not text:
        return False, "Content is empty; nothing copied to clipboard."

    if sys.platform == "win32":
        ps = _find_powershell()
        if not ps:
            return False, "PowerShell not found to write clipboard."
        tmp_path: Path | None = None
        ps_var = chr(36)
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".txt", delete=False
            ) as tmp:
                tmp.write(text)
                tmp_path = Path(tmp.name)
            env = os.environ.copy()
            env["CLUTCHED_CLIP_TMP"] = str(tmp_path)
            script = (
                f"{ps_var}text = [System.IO.File]::ReadAllText("
                f"{ps_var}env:CLUTCHED_CLIP_TMP, [System.Text.UTF8Encoding]::new({ps_var}false)); "
                f"Set-Clipboard -Value {ps_var}text"
            )
            subprocess.run(
                [ps, "-NoProfile", "-STA", "-Command", script],
                check=True,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            return True, "Copied to clipboard (UTF-8)."
        except Exception as err:
            return False, f"Failed to write clipboard via PowerShell: {err}"
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    if sys.platform == "darwin":
        cmd = ["pbcopy"]
    elif shutil.which("wl-copy"):
        cmd = ["wl-copy"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard"]
    else:
        return False, "No supported clipboard utility found on this OS."

    try:
        subprocess.run(cmd, input=text, check=True, text=True, encoding="utf-8")
        return True, "Copied to clipboard."
    except Exception as err:
        return False, f"Failed to write clipboard: {err}"


def read_text() -> tuple[bool, str]:
    if sys.platform == "win32":
        ps = _find_powershell()
        if not ps:
            return False, "PowerShell not found to read clipboard."
        tmp_path: Path | None = None
        ps_var = chr(36)
        try:
            fd, raw_name = tempfile.mkstemp(suffix=".txt")
            os.close(fd)
            tmp_path = Path(raw_name)
            env = os.environ.copy()
            env["CLUTCHED_CLIP_TMP"] = str(tmp_path)
            script = (
                f"{ps_var}text = Get-Clipboard -Raw; "
                f"if ({ps_var}null -eq {ps_var}text) {{ {ps_var}text = '' }}; "
                f"[System.IO.File]::WriteAllText("
                f"{ps_var}env:CLUTCHED_CLIP_TMP, [string]{ps_var}text, "
                f"[System.Text.UTF8Encoding]::new({ps_var}false))"
            )
            subprocess.run(
                [ps, "-NoProfile", "-STA", "-Command", script],
                check=True,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            content = tmp_path.read_text(encoding="utf-8-sig")
            return True, content
        except Exception as err:
            return False, f"Failed to read clipboard via PowerShell: {err}"
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    if sys.platform == "darwin":
        cmd = ["pbpaste"]
    elif shutil.which("wl-paste"):
        cmd = ["wl-paste", "--no-newline"]
    elif shutil.which("xclip"):
        cmd = ["xclip", "-selection", "clipboard", "-o"]
    else:
        return False, "No supported clipboard utility found on this OS."

    try:
        result = subprocess.run(
            cmd, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        return True, result.stdout
    except Exception as err:
        return False, f"Failed to read clipboard: {err}"