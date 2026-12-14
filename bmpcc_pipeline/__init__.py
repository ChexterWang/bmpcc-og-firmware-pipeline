"""BMPCC OG (original Pocket Cinema Camera) firmware patching pipeline."""

from .patcher import (
    STOCK_SHA256,
    FirmwareImage,
    CameraSetup,
    PatchConflictError,
    build_patched,
    inspect,
    verify,
)
from .patches import PATCHES, build_selected, check, get_patch, ordered

__all__ = [
    "STOCK_SHA256",
    "FirmwareImage",
    "CameraSetup",
    "PatchConflictError",
    "build_patched",
    "build_selected",
    "check",
    "inspect",
    "ordered",
    "verify",
    "PATCHES",
    "get_patch",
]

__version__ = "1.0.0"
