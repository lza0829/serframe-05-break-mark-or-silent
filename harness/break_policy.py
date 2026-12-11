"""断流口径：两种认定口径的选择与持久化。

口径只有两种：
- ``count``：断流计入标记（长拉低记一记断流，且收字成列不得把它当普通数据帧起位）；
- ``ignore``：断流不计入（长拉低只当普通低电平，断流标记保持为空）。

同一份长拉低样本上，两种口径的断流标记必须完全相反。
页面、发沿线拍、通关并卷都从这一处取口径，避免各页另起一套说法。
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
STATE = RUNS / "break_policy.txt"

POLICIES = ("count", "ignore")
DEFAULT = "count"

LABEL = {
    "count": "断流计入标记",
    "ignore": "断流不计入",
}
# 页面口径的一句话说明
BLURB = {
    "count": "长拉低按「断流计入标记」口径认定：记一记断流，且不当普通数据帧收。",
    "ignore": "长拉低按「断流不计入」口径认定：只当普通低电平，断流标记保持为空。",
}
OPPOSITE = {"count": "ignore", "ignore": "count"}


def _normalize(name: str | None) -> str | None:
    if not name:
        return None
    low = str(name).strip().lower()
    if low in POLICIES:
        return low
    # 容许传入目录名 break_count / break_ignore
    if low in ("break_count", "count", "计入", "计入标记"):
        return "count"
    if low in ("break_ignore", "ignore", "不计入", "不计入标记"):
        return "ignore"
    return None


def active() -> str:
    """当前认定口径：环境变量优先，其次持久化状态，最后默认。"""
    env = _normalize(os.environ.get("SF_BREAK_POLICY"))
    if env:
        return env
    try:
        val = _normalize(STATE.read_text(encoding="utf-8"))
        if val:
            return val
    except OSError:
        pass
    return DEFAULT


def set_active(name: str) -> str:
    """把认定口径拨到指定一侧并持久化；非法名字回落当前口径。"""
    val = _normalize(name)
    if val is None:
        return active()
    RUNS.mkdir(parents=True, exist_ok=True)
    STATE.write_text(val + "\n", encoding="utf-8")
    return val


def toggle() -> str:
    return set_active(OPPOSITE[active()])
