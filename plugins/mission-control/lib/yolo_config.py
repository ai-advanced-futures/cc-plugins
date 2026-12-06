# lib/yolo_config.py
"""YOLO config — propagates automation flags and evaluates break conditions."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

YOLO_CONFIDENCE_THRESHOLD = 0.5


class PermissionMode(str, Enum):
    INTERACTIVE = "interactive"
    YOLO = "yolo"
    SUPERVISED = "supervised"


class DestructiveOpPolicy(str, Enum):
    BLOCK = "block"
    CONFIRM = "confirm"
    ALLOW = "allow"


@dataclass
class YoloConfig:
    permission_mode: PermissionMode = PermissionMode.INTERACTIVE
    destructive_op_policy: DestructiveOpPolicy = DestructiveOpPolicy.CONFIRM
    confidence_threshold: float = YOLO_CONFIDENCE_THRESHOLD

    @property
    def automated(self) -> bool:
        return self.permission_mode == PermissionMode.YOLO


def build_dispatch_context_with_yolo(config: YoloConfig, plugin_name: str) -> dict:
    ctx: dict = {
        "plugin_name": plugin_name,
        "permission_mode": config.permission_mode.value,
        "destructive_op_policy": config.destructive_op_policy.value,
    }
    if config.automated:
        ctx["automated"] = True
    return ctx


def is_high_risk_yolo_block(
    config: YoloConfig,
    overall_confidence: float,
    is_da_checkpoint: bool = False,
) -> bool:
    if config.permission_mode != PermissionMode.YOLO:
        return False
    if is_da_checkpoint:
        return True
    return overall_confidence < config.confidence_threshold
