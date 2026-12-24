"""VT-14 Pre-Merge Prototype: semantic `compute_change` tool (zero edits to backend/).

Eliminates sign-flip errors like `fb:01858` (model passing `(848 - 828) / 848 = +2.4%` instead of `(828 - 848) / 848 = -2.4%`)
by taking explicit `prior_value` and `current_value` arguments and deterministically returning:
  - diff = current - prior (exact signed difference)
  - pct_change = (current - prior) / abs(prior) * 100 (for plain numbers when prior != 0)
  - percentage_point_diff = current - prior (for % inputs, alongside relative pct_change when prior != 0)
  - direction = "increase" | "decrease" | "unchanged"
Reuses `tool_func` number/scale parsing so mixed scales (e.g., millions vs billions, or thousands vs millions) are aligned automatically.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSIONS_DIR = Path(__file__).resolve().parents[2]
if str(VERSIONS_DIR) not in sys.path:
    sys.path.insert(0, str(VERSIONS_DIR))

from app.modules.generation import tool_func  # noqa: E402

CANNOT_CHANGE = (
    "cannot compute_change: pass plain numbers (or % / accounting parentheses like '(120)') for prior_value and current_value; "
    "never pass arithmetic expressions (call `calculate` first if an input must be derived)"
)
CANNOT_CHANGE_SCALE = (
    "cannot compute_change: prior_value and current_value are in different scales; include the scale on both (e.g., '1.2 billion' and '850 million')"
)

CHANGE_TOOL = {
    "type": "function",
    "function": {
        "name": "compute_change",
        "description": (
            "Compute the exact signed change, percentage change (or percentage-point difference for % inputs), and direction "
            "from an earlier/baseline value (`prior_value`) to a later/target value (`current_value`). "
            "Always use this for YoY growth, period-over-period change, or margin/ratio change instead of manual subtraction in `calculate`."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "description": "Short name of the metric being compared"},
                "prior_label": {"type": "string", "description": "Earlier/baseline period or entity label (e.g. 'FY2022', 'Q2 2022')"},
                "prior_value": {"type": "string", "description": "Plain number or % for the earlier/baseline value (e.g. '848', '(120)', '12.7%')"},
                "current_label": {"type": "string", "description": "Later/target period or entity label (e.g. 'FY2023', 'Q2 2023')"},
                "current_value": {"type": "string", "description": "Plain number or % for the later/target value (e.g. '828', '150', '21.1%')"},
            },
            "required": ["prior_value", "current_value"],
        },
    },
}

TOOLS_V2 = [*tool_func.TOOLS, CHANGE_TOOL]


def _parse_val_and_scale(raw: Any, label: str, source: str) -> Optional[Tuple[str, float, Any, Optional[str], bool]]:
    if isinstance(raw, bool) or raw is None:
        return None
    scale, written = None, False
    val_in = raw
    if isinstance(raw, str):
        m = tool_func._VALUE_SCALE.match(raw.strip())
        if m:
            val_in = m[1] + (m[3] or "")
            scale = tool_func._SCALE_WORDS[m[2].lower()]
            written = True
    got = tool_func._parse_compare_value(val_in)
    if got is None or got[0] == "date" or (scale and got[0] != "num"):
        return None
    kind, num, disp = got
    if kind == "num" and not scale:
        named = {tool_func._SCALE_WORDS[w.lower()] for w in tool_func._LABEL_SCALE.findall(label or "")}
        scale = named.pop() if len(named) == 1 else tool_func._scale_in_source(val_in, source)
    return kind, num, disp, scale, written


def run_compute_change(arguments: str, source: str = "") -> Dict[str, Any]:
    try:
        args = json.loads(arguments)
    except (ValueError, AttributeError):
        return {"error": CANNOT_CHANGE}
    if not isinstance(args, dict):
        return {"error": CANNOT_CHANGE}

    prior_label = str(args.get("prior_label") or "prior").strip()
    current_label = str(args.get("current_label") or "current").strip()
    metric = str(args.get("metric") or "").strip()

    p = _parse_val_and_scale(args.get("prior_value"), f"{metric} {prior_label}", source)
    c = _parse_val_and_scale(args.get("current_value"), f"{metric} {current_label}", source)
    if p is None or c is None:
        return {"error": CANNOT_CHANGE}
    p_kind, p_val, p_disp, p_scale, p_written = p
    c_kind, c_val, c_disp, c_scale, c_written = c
    if p_kind != c_kind:
        return {"error": CANNOT_CHANGE}

    scale_used: Optional[str] = None
    if p_kind == "num" and (p_written or c_written or len({p_scale, c_scale} - {None}) > 1):
        if (p_scale is None and p_val != 0) or (c_scale is None and c_val != 0):
            return {"error": CANNOT_CHANGE_SCALE}
        if p_scale != c_scale and p_scale and c_scale:
            # Normalize to the current_value's scale for readability
            factor = tool_func.SCALES[p_scale] / tool_func.SCALES[c_scale]
            p_val = p_val * factor
            scale_used = c_scale
        else:
            scale_used = c_scale or p_scale

    diff = tool_func._fmt_num(c_val - p_val)
    direction = "increase" if c_val > p_val else ("decrease" if c_val < p_val else "unchanged")
    out: Dict[str, Any] = {
        "prior_label": prior_label,
        "prior_value": tool_func._fmt_num(p_val) if p_kind == "num" else p_disp,
        "current_label": current_label,
        "current_value": tool_func._fmt_num(c_val) if c_kind == "num" else c_disp,
        "direction": direction,
    }
    if metric:
        out["metric"] = metric
    if scale_used:
        out["scale"] = scale_used
    if p_kind == "pct":
        out["percentage_point_diff"] = diff
        out["basis_points_diff"] = tool_func._fmt_num((c_val - p_val) * 100)
    else:
        out["diff"] = diff
        if p_val != 0:
            out["pct_change"] = tool_func._fmt_num((c_val - p_val) / abs(p_val) * 100)
        else:
            out["pct_change"] = None
    return out


def dispatch_tool_v2(name: str, arguments: str, source: str = "") -> Dict[str, Any]:
    if name == "compute_change":
        return run_compute_change(arguments, source)
    return tool_func.dispatch_tool(name, arguments, source)
