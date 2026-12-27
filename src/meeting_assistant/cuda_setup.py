"""Make the pip-installed NVIDIA DLLs (cuBLAS, cuDNN) visible to CTranslate2 on Windows.

Import this module before creating a faster_whisper.WhisperModel on the GPU.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_DONE = False


def register_cuda_dlls() -> list[str]:
    """Add every site-packages/nvidia/*/bin folder to the DLL search path. Returns the folders added."""
    global _DONE
    added: list[str] = []
    if _DONE or sys.platform != "win32":
        return added
    for site in map(Path, sys.path):
        nvidia = site / "nvidia"
        if not nvidia.is_dir():
            continue
        for bin_dir in nvidia.glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
            added.append(str(bin_dir))
    _DONE = True
    return added


register_cuda_dlls()
