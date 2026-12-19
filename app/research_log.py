"""讀取 repo 裡的研究日誌（Claude 每日排程寫入的日報、週報、月報與結構化資料）。

檔案位置：research_log/（說明見 research_log/README.md）。網站只讀取，不修改。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent / "research_log"
KINDS = {"daily": "日報", "weekly": "週報", "monthly": "月報"}


def reports(kind: str) -> list[tuple[str, Path]]:
    """（檔名去掉 .md, 路徑），新到舊。同一天第二次執行的檔案是 YYYY-MM-DD-2。"""
    folder = ROOT / "reports" / kind
    if not folder.exists():
        return []
    return sorted(((p.stem, p) for p in folder.glob("*.md")), key=lambda x: x[0], reverse=True)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def data_files() -> list[Path]:
    folder = ROOT / "data" / "daily"
    return sorted(folder.glob("*.json"), reverse=True) if folder.exists() else []


def load_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def cumulative_line(md: str) -> str | None:
    """日報第 7 節的「累計（11/16 起）：…」這一行（排程自己計算的累計命中率）。"""
    m = re.search(r"^- 累計[^\n]*", md, flags=re.M)
    return m.group(0)[2:].strip() if m else None


def header_line(md: str) -> str | None:
    """日報開頭的「產出時間：…｜預測目標交易日：…」。"""
    m = re.search(r"^產出時間：[^\n]*", md, flags=re.M)
    return m.group(0).strip() if m else None


def predictions_and_results() -> pd.DataFrame:
    """從已同步的 JSON 整理所有事前預測，並對上之後日報的評估結果（依 impact_id）。"""
    preds, evals = [], {}
    for path in data_files():
        d = load_json(path)
        if not d:
            continue
        for p in d.get("event_impact") or []:
            preds.append({"impact_id": p.get("impact_id"), "寫入日": d.get("report_date"),
                          "目標交易日": p.get("target_trading_day"), "層級": p.get("layer"), "標的": p.get("target"),
                          "方向": p.get("direction"), "信心": p.get("confidence"), "理由": p.get("rationale")})
        for e in d.get("evaluations") or []:
            if e.get("impact_id"):
                evals[e["impact_id"]] = e
    if not preds:
        return pd.DataFrame()
    df = pd.DataFrame(preds).drop_duplicates("impact_id")
    df["結果"] = df["impact_id"].map(lambda i: (evals.get(i) or {}).get("result") or "待評估")
    df["實際"] = df["impact_id"].map(lambda i: _actual(evals.get(i)))
    return df.sort_values(["目標交易日", "impact_id"], ascending=[False, True])


def _actual(e: dict | None) -> str:
    if not e:
        return "—"
    if e.get("excess_return_pct") is not None:
        return f"超額 {e['excess_return_pct']:+.2f}"
    if e.get("actual_change_pct") is not None:
        return f"{e['actual_change_pct']:+.2f}%"
    return "—"


def coverage() -> dict:
    """已同步到網站的日期範圍與數量。"""
    daily = [s for s, _ in reports("daily")]
    return {"daily": len(daily), "weekly": len(reports("weekly")), "monthly": len(reports("monthly")),
            "data": len(data_files()), "first": min(daily) if daily else None, "last": max(daily) if daily else None}
