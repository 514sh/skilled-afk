"""Inference policy — maps device capabilities to backend + quantization.

`pick_quantization` implements the FR-7 acceptance heuristics:

  - CPU only             → Q4_K_M
  - CUDA, <8 GB VRAM     → Q4_K_M
  - CUDA, ≥8 GB VRAM     → Q5_K_M
  - Metal (Apple Silicon)→ Q5_K_M
  - ROCm, ≥8 GB VRAM     → Q5_K_M

The user can override the heuristic by setting `model.quantization` in
config; `pick_quantization` is the *default* policy, not a hard rule.
"""

from __future__ import annotations

from typing import Literal

from skilled_afk.device import DeviceClass

Quantization = Literal["Q4_K_M", "Q5_K_M", "Q8_0", "FP16"]


def pick_quantization(device_class: DeviceClass, vram_gb: int) -> Quantization:
    """Return the default GGUF quantization for `device_class` / `vram_gb`.

    Args:
        device_class: One of "cpu", "cuda", "metal", "rocm".
        vram_gb: GPU VRAM in gigabytes (0 if no GPU).

    Returns:
        The recommended quantization tag. Always one of the FR-7 values.
    """
    if device_class == "cpu":
        return "Q4_K_M"
    if device_class == "cuda":
        return "Q5_K_M" if vram_gb >= 8 else "Q4_K_M"
    if device_class == "metal":
        return "Q5_K_M"
    if device_class == "rocm":
        return "Q5_K_M" if vram_gb >= 8 else "Q4_K_M"
    return "Q4_K_M"


__all__ = ["Quantization", "pick_quantization"]
