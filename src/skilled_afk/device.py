"""Device detection — figures out what hardware the CLI is running on.

The `detect()` function returns a `DeviceInfo` describing the host:
device class (cpu / cuda / metal / rocm), available VRAM (if a GPU is
present), and the amount of system RAM. The `pick_quantization()`
function (in `skilled_afk.inference`) uses this info to choose a
sensible GGUF quantization for the model.

Detection is best-effort. In CI / containers without a GPU, we always
report `cpu` with 0 GB VRAM. Real hardware detection is in v0.1.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DeviceClass = Literal["cpu", "cuda", "metal", "rocm"]


@dataclass(frozen=True)
class DeviceInfo:
    """A snapshot of the host's compute capabilities.

    Attributes:
        device_class: One of "cpu", "cuda", "metal", "rocm". Used by
            `pick_quantization` to select a backend-appropriate quant.
        vram_gb: Total VRAM in gigabytes (0 if no GPU). Used to decide
            between Q4_K_M (small) and Q5_K_M / FP16 (large) on CUDA.
        ram_gb: System RAM in gigabytes. Informational; not currently
            used for quantization selection.
    """

    device_class: DeviceClass
    vram_gb: int
    ram_gb: int


def detect() -> DeviceInfo:
    """Best-effort device detection for the current host.

    Detection order (first hit wins):
      1. CUDA — `nvidia-smi` on PATH and reports a GPU
      2. ROCm — `rocm-smi` on PATH and reports a GPU
      3. Metal — running on macOS / Darwin (Apple Silicon or Intel iGPU)
      4. CPU   — fallback

    VRAM is parsed from the tool's output where possible; otherwise 0.
    """
    vram_gb = 0
    if _which("nvidia-smi"):
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if out.returncode == 0 and out.stdout.strip():
                # First GPU's VRAM in MiB → GB.
                mib = int(out.stdout.strip().splitlines()[0].strip())
                vram_gb = max(0, mib // 1024)
                return DeviceInfo(device_class="cuda", vram_gb=vram_gb, ram_gb=_system_ram_gb())
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if _which("rocm-smi"):
        try:
            out = subprocess.run(
                ["rocm-smi", "--showmeminfo", "vram", "--csv"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if out.returncode == 0 and out.stdout.strip():
                return DeviceInfo(device_class="rocm", vram_gb=vram_gb, ram_gb=_system_ram_gb())
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if _is_macos():
        return DeviceInfo(device_class="metal", vram_gb=0, ram_gb=_system_ram_gb())
    return DeviceInfo(device_class="cpu", vram_gb=0, ram_gb=_system_ram_gb())


def _which(name: str) -> str | None:
    """Return the path to `name` if it's on PATH, else None."""
    return shutil.which(name)


def _is_macos() -> bool:
    """True when running on macOS / Darwin (Apple Silicon or Intel iGPU)."""
    try:
        has_system = Path("/System").exists()
        has_dyld = Path("/usr/libexec/dyld_shared_cache_x86_64h").exists()
        return (has_system and has_dyld) or _uname_is_darwin()
    except OSError:
        return False


def _uname_is_darwin() -> bool:
    """Fallback: use `uname -s` to detect Darwin."""
    try:
        out = subprocess.run(
            ["uname", "-s"], capture_output=True, text=True, timeout=2, check=False
        )
        return out.returncode == 0 and out.stdout.strip() == "Darwin"
    except (OSError, subprocess.TimeoutExpired):
        return False


def _system_ram_gb() -> int:
    """Best-effort system RAM in GB; 0 if it can't be determined."""
    try:
        out = subprocess.run(
            ["awk", "/MemTotal:/ {print int($2/1024/1024)}", "/proc/meminfo"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            return int(out.stdout.strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return 0


__all__ = ["DeviceClass", "DeviceInfo", "detect"]
