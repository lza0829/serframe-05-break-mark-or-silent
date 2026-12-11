"""断流样本读数：解析断流标记页的长拉低样本日志，按当前口径给出一致结论。

日志由 ``scripts/run_break.sh`` 第二遍（tb_break_samples）产出，每行形如::

    BRK_SNAP <name> cnt_seen=.. ign_seen=.. cnt_delta=.. ign_delta=..

``cnt_*`` 为「断流计入标记」口径下的读数，``ign_*`` 为「断流不计入」口径下的读数。
两条口径跑的是同一段波形，因此同一份长拉低样本上其有无断流标记必然相反。
"""

from __future__ import annotations

from pathlib import Path

from harness import break_policy

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
LOG = RUNS / "break_samples.log"

# 四组长拉低样本：长度与落点各不相同，口径必须统一
LONG = ("longer", "critical", "idle_gap", "midframe")
# 短低电平对照：从未出现长拉低，两边都不得点亮标记
CONTROL = ("idle_frame_ok", "control_short", "control_glitch", "control_below")

LABEL = {
    "longer": "更长拉低（空闲线超长）",
    "critical": "临界长度（恰好够长）",
    "idle_gap": "长拉低落在帧间空闲期",
    "midframe": "长拉低落在帧传输中途",
    "idle_frame_ok": "前一短帧正常收成",
    "control_short": "常规短帧对照",
    "control_glitch": "短毛刺对照",
    "control_below": "差一点够长对照",
}
# 页面只列出四组长拉低样本 + 两条关键短帧对照
SHOW = ("longer", "critical", "idle_gap", "midframe", "control_short", "control_glitch", "control_below")


def _parse(line: str) -> tuple[str, dict[str, int]] | None:
    parts = line.strip().split()
    if len(parts) < 3 or parts[0] != "BRK_SNAP":
        return None
    name = parts[1]
    nums: dict[str, int] = {}
    for kv in parts[2:]:
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        try:
            nums[k] = int(v)
        except ValueError:
            continue
    return name, nums


def readings() -> dict[str, dict[str, int]]:
    """读日志，返回 name -> {cnt_seen, ign_seen, cnt_delta, ign_delta, ...}。"""
    if not LOG.exists():
        return {}
    out: dict[str, dict[str, int]] = {}
    for ln in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        item = _parse(ln)
        if item:
            out[item[0]] = item[1]
    return out


def _mark(nums: dict[str, int], policy: str) -> int:
    key = "cnt_seen" if policy == "count" else "ign_seen"
    return int(nums.get(key, 0))


def _delta(nums: dict[str, int], policy: str) -> int:
    key = "cnt_delta" if policy == "count" else "ign_delta"
    return int(nums.get(key, 0))


def canonical_waveform(policy: str) -> str:
    """发沿线拍 / 断流标记 / 通关并卷共用的一句波形描述。"""
    if policy == "count":
        return ("长拉低：记一记断流；该长度低电平不被当作普通数据帧起位成功。"
                "常规短低电平：标记为空。")
    return ("长拉低：只当普通低电平，断流标记为空。"
            "常规短低电平：标记为空。")


def evaluate(policy: str) -> dict:
    """按口径核验全部样本，返回页面用的结论与表格。

    判定规则：
    - 四组长拉低样本：计入口径必须记断流，且不得把长低电平当数据帧收成；
      不计入口径必须无断流记录。
    - 短低电平对照：两种口径都不得点亮标记。
    """
    data = readings()
    rows: list[list[str]] = []
    problems: list[str] = []
    for name in SHOW:
        nums = data.get(name)
        if not nums:
            problems.append(f"{name} 缺少读数")
            rows.append([LABEL.get(name, name), "缺读数", "缺读数", "缺读数", "未过"])
            continue
        cnt_mark = _mark(nums, "count")
        ign_mark = _mark(nums, "ignore")
        active_mark = _mark(nums, policy)
        is_long = name in LONG
        ok = False
        if is_long:
            opposite = cnt_mark == 1 and ign_mark == 0
            under_policy = (active_mark == 1) if policy == "count" else (active_mark == 0)
            no_false_frame = _delta(nums, "count") == 0  # 计入口径下不得收成假帧
            ok = opposite and under_policy and no_false_frame
            if not opposite:
                problems.append(f"{name} 两口径未成对相反")
            elif not under_policy:
                problems.append(f"{name} 当前口径标记不符")
            elif not no_false_frame:
                problems.append(f"{name} 长低电平被误判成起位成功")
        else:
            ok = cnt_mark == 0 and ign_mark == 0
            if not ok:
                problems.append(f"{name} 对照样本被点亮")
        rows.append([
            LABEL.get(name, name),
            "有断流" if cnt_mark else "无断流",
            "有断流" if ign_mark else "无断流",
            "有断流" if active_mark else "无断流",
            "过" if ok else "未过",
        ])
    return {
        "policy": policy,
        "policy_label": break_policy.LABEL[policy],
        "waveform": canonical_waveform(policy),
        "rows": rows,
        "problems": problems,
        "ok": bool(data) and not problems and all(r[-1] == "过" for r in rows),
    }


def swapped_pair(before: str, after: str) -> dict:
    """把口径从 before 拨到 after 时，更长拉低与临界长度两份样本的有无标记如何互换。"""
    data = readings()
    return {
        "from": before,
        "to": after,
        "longer_before": _mark(data.get("longer", {}), before),
        "longer_after": _mark(data.get("longer", {}), after),
        "critical_before": _mark(data.get("critical", {}), before),
        "critical_after": _mark(data.get("critical", {}), after),
    }
