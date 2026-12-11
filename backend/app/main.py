"""串帧控制面：只回 title/summary/lines/table/report，禁止把原始结构包甩给页面。"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from harness import break_policy, break_samples, suite

app = FastAPI(title="串帧", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "policy" in payload:
        out["policy"] = str(payload["policy"])
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    return out


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "串帧控制面可用",
            "lines": ["异步成帧观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/txwave")
def api_txwave():
    return ui_only(suite.run_tx_wave())


@app.get("/api/rxbytes")
def api_rxbytes():
    return ui_only(suite.rx_view())


@app.get("/api/edges")
def api_edges():
    return ui_only(suite.edges_view())


@app.post("/api/parity")
def api_parity():
    return ui_only(suite.parity_view())


@app.post("/api/baud")
def api_baud():
    return ui_only(suite.baud_view())


@app.post("/api/break")
def api_break():
    return ui_only(suite.break_view())


@app.get("/api/break/policy")
def api_break_policy():
    pol = break_policy.active()
    return ui_only(
        {
            "title": "断流认定口径",
            "summary": break_policy.BLURB[pol],
            "lines": [
                f"当前口径：{break_policy.LABEL[pol]}",
                "把口径拨到对面后，更长拉低与临界长度两份样本的有无断流标记必须成对互换。",
            ],
            "table": {
                "headers": ["口径", "长拉低"],
                "rows": [
                    ["断流计入标记", "记一记断流，且不当普通数据帧起位"],
                    ["断流不计入", "只当普通低电平，标记为空"],
                ],
            },
            "policy": pol,
            "ok": True,
        }
    )


@app.post("/api/break/policy")
def api_break_policy_set(payload: dict | None = None):
    payload = payload or {}
    want = payload.get("policy")
    before = break_policy.active()
    # 不指定时拨到对面，便于页面一键对照
    pol = break_policy.toggle() if not want else break_policy.set_active(want)
    ev = break_samples.evaluate(pol)
    swap = break_samples.swapped_pair(before, pol)
    return ui_only(
        {
            "title": "断流认定口径",
            "summary": f"已拨到「{break_policy.LABEL[pol]}」",
            "lines": [
                f"当前口径：{break_policy.LABEL[pol]}",
                break_samples.canonical_waveform(pol),
                f"更长拉低：拨前 {swap['longer_before']}（{break_policy.LABEL[before]}）→ 拨后 {swap['longer_after']}（{break_policy.LABEL[pol]}）",
                f"临界长度：拨前 {swap['critical_before']} → 拨后 {swap['critical_after']}",
            ],
            "table": {
                "headers": ["样本", "本口径"],
                "rows": [[r[0], r[3]] for r in ev["rows"]],
            },
            "policy": pol,
            "ok": ev["ok"],
        }
    )


@app.get("/api/loop")
def api_loop():
    return ui_only(suite.loop_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.neighbor_view())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.run_suite())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
