"""網站共用的設計規範、格式與圖表元件（第二版：深色金融情報風格，2026-12-19）。

設計規範（所有頁面共用）：
- 底色：深藍灰（不用純黑）；卡片用較淺的灰藍分層；分隔線細、少用粗邊框。
- 台股漲跌：紅＝上漲、綠＝下跌、灰＝持平（UP／DOWN／FLAT），顏色之外一律搭配 ▲▼■ 與正負號。
- 事件對台股的「影響方向」是 AI 推論，另用藍／橙／灰／紫（POS／NEG／NEU／UNC），不和漲跌紅綠混用。
- 字級：頁面標題 1.6rem、區塊標題 1.15rem、卡片標題 1.02rem、內文 0.93rem、註記 0.78rem；圓角 10px；區塊間距 2rem。
- 數字：千分位、固定小數位、等寬數字；利率類變化用「個百分點」。
- 每個數字與圖表都標出資料來源與資料日期。
"""
from __future__ import annotations

import html
import math
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ─── 顏色（台股慣例：紅漲綠跌） ───
UP, DOWN, FLAT = "#E35D65", "#38A982", "#98A6B8"
# 事件影響方向（AI 推論）專用，不用紅綠
POS, NEG, NEU, UNC = "#5B9BD5", "#E0904A", "#98A6B8", "#B39DDB"
BG, SURFACE, RAISED = "#0F1722", "#162130", "#1C293B"
INK, MUTED, GRID = "#E4E9F0", "#98A6B8", "#223146"
BORDER = "#26354A"
ACCENT = "#5B9BD5"
WARN = "#D9A441"
# 類別色（比較圖、事件時間軸）：避開紅綠，免得和漲跌混淆；比較圖最多 3 條線
SERIES = ["#5B9BD5", "#E0904A", "#B39DDB", "#E6C95A", "#E58FB5", "#7FD1D9"]
FONT = "'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', system-ui, -apple-system, sans-serif"

CSS = f"""
<style>
.block-container {{padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1280px; padding-left: 2rem; padding-right: 2rem;}}
html, body, .stApp, .stMarkdown, .stText, button, input, textarea, select {{font-family: {FONT};}}
[data-testid="stIconMaterial"], .material-symbols-rounded {{font-family: "Material Symbols Rounded" !important;}}
.stApp {{background: {BG};}}
h1 {{font-size: 1.6rem !important; font-weight: 700 !important; letter-spacing: .01em; color: {INK};}}
h3 {{font-size: 1.15rem !important; font-weight: 700 !important; color: {INK};}}
p, li {{font-size: .93rem; line-height: 1.7;}}
a {{color: {ACCENT};}}
hr {{border-color: {BORDER} !important;}}
[data-testid="stMetricValue"] {{font-variant-numeric: tabular-nums;}}
[data-testid="stCaptionContainer"] {{color: {MUTED};}}
[data-testid="stSidebar"] {{background: {SURFACE}; border-right: 1px solid {BORDER};}}
[data-testid="stExpander"] details {{border: 1px solid {BORDER} !important; border-radius: 10px !important; background: {SURFACE};}}
[data-testid="stDataFrame"] {{border: 1px solid {BORDER}; border-radius: 10px;}}
[data-testid="stTabs"] [data-baseweb="tab-list"] {{gap: 4px; border-bottom: 1px solid {BORDER};}}
[data-testid="stPageLink"] a {{border-radius: 8px;}}
[data-testid="stPageLink"] p {{color: {ACCENT}; font-size: .88rem;}}

/* 區塊標題 */
.sec {{margin: 2rem 0 .85rem; padding-bottom: .45rem; border-bottom: 1px solid {BORDER};}}
.sec .t {{font-size: 1.15rem; font-weight: 700; color: {INK}; line-height: 1.35;}}
.sec .t::before {{content: ""; display: inline-block; width: 4px; height: 1em; background: {ACCENT}; border-radius: 2px;
                  margin-right: 10px; vertical-align: -2px;}}
.sec .s {{font-size: .8rem; color: {MUTED}; margin-top: 4px;}}
.subhead {{font-size: 1rem; font-weight: 700; color: {INK}; margin: 1.5rem 0 .45rem;}}
.overline + .subhead {{margin-top: .1rem;}}
.gap-after {{height: 16px;}}
.overline {{font-size: .72rem; font-weight: 600; letter-spacing: .08em; color: {MUTED}; text-transform: uppercase; margin-bottom: 4px;}}

/* 標籤 */
.tag {{display:inline-block; padding:1px 9px; border-radius:999px; font-size:.74rem; line-height:1.6; margin:0 4px 4px 0;
      border:1px solid {BORDER}; background:{RAISED}; color:{INK}; white-space:nowrap; vertical-align:middle;}}
.tag.up {{background: rgba(227,93,101,.12); border-color: rgba(227,93,101,.45); color:{UP};}}
.tag.down {{background: rgba(56,169,130,.12); border-color: rgba(56,169,130,.45); color:{DOWN};}}
.tag.flat {{color:{MUTED};}}
.tag.pos {{background: rgba(91,155,213,.12); border-color: rgba(91,155,213,.45); color:{POS};}}
.tag.neg {{background: rgba(224,144,74,.12); border-color: rgba(224,144,74,.45); color:{NEG};}}
.tag.unc {{background: rgba(179,157,219,.12); border-color: rgba(179,157,219,.45); color:{UNC};}}
.tag.warn {{background: rgba(217,164,65,.12); border-color: rgba(217,164,65,.45); color:{WARN};}}
.tag.imp {{color:{MUTED};}}
.tag.imp5, .tag.imp4 {{background: rgba(91,155,213,.16); border-color: rgba(91,155,213,.5); color:#cfe2f5; font-weight:600;}}
.lbl {{display:inline-block; font-size:.7rem; font-weight:700; padding:0 6px; border-radius:4px; margin-right:6px; vertical-align:1px;}}
.lbl.fact {{background: rgba(91,155,213,.16); color:#9cc4ea;}}
.lbl.infer {{background: rgba(179,157,219,.16); color:{UNC};}}
.lbl.unconf {{background: rgba(217,164,65,.16); color:{WARN};}}
.lbl.gap {{background: {RAISED}; color:{MUTED}; border:1px solid {BORDER};}}
.lbl.impact {{background: {RAISED}; color:{MUTED}; border:1px solid {BORDER};}}
.ind {{display:flex; justify-content:space-between; align-items:baseline; gap:8px; flex-wrap:wrap;}}
.ind b {{font-size:.95rem;}}
.num.up {{color:{UP}; font-weight:600;}} .num.down {{color:{DOWN}; font-weight:600;}} .num.hl {{color:{INK}; font-weight:600;}}

/* 註記與來源 */
.src {{color:{MUTED}; font-size:.78rem; line-height:1.55;}}
.src a {{color:{MUTED}; text-decoration: underline; text-decoration-color: {BORDER};}}
.muted {{color:{MUTED};}}
.status {{display:flex; flex-wrap:wrap; gap:6px 14px; font-size:.78rem; color:{MUTED}; margin:-.2rem 0 .4rem;}}
.status b {{color:{INK}; font-weight:600;}}

/* 指標卡（CSS grid：寬螢幕多欄、手機兩欄；卡片等高） */
.kpis {{display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:10px; margin:.2rem 0 .5rem;}}
.kpi {{background:{SURFACE}; border:1px solid {BORDER}; border-radius:10px; padding:12px 14px; min-width:0;
      display:flex; flex-direction:column;}}
.kpi .l {{font-size:.76rem; color:{MUTED}; margin-bottom:4px; letter-spacing:.02em;}}
.kpi .v {{font-size:1.4rem; font-weight:700; color:{INK}; font-variant-numeric: tabular-nums; line-height:1.25;
         white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.kpi .v small {{font-size:.76rem; font-weight:500; color:{MUTED}; margin-left:3px;}}
.kpi .d {{font-size:.84rem; font-weight:600; font-variant-numeric: tabular-nums; margin-top:2px;}}
.kpi .n {{font-size:.72rem; color:{MUTED}; margin-top:auto; padding-top:6px; line-height:1.4;}}
.kpis.cols6 {{grid-template-columns: repeat(6, minmax(0, 1fr));}}
.kpis.cols7 {{grid-template-columns: repeat(7, minmax(0, 1fr));}}
.kpis.cols4 {{grid-template-columns: repeat(4, minmax(0, 1fr));}}
.kpis.cols2 {{grid-template-columns: repeat(2, minmax(0, 1fr));}}
.kpis.cols6 .kpi .v, .kpis.cols7 .kpi .v {{font-size:1.22rem;}}
@media (max-width: 1180px) {{ .kpis.cols6, .kpis.cols7 {{grid-template-columns: repeat(3, minmax(0, 1fr));}} }}
.kpis.compact .kpi .v {{font-size:1.12rem;}}
.kpis.compact .kpi {{padding:10px 12px;}}

/* 卡片：st.container(border=True, key="card-...") 會帶 st-key-card-... 這個 class */
[class*="st-key-card"] {{border-color:{BORDER} !important; border-radius:10px !important; background:{SURFACE};}}
[class*="st-key-panel"] {{background:{RAISED}; border:1px solid {BORDER} !important; border-radius:10px !important; padding:14px 18px;}}
.card-title {{font-size:1.02rem; font-weight:700; color:{INK}; line-height:1.5; margin:2px 0 6px;}}
.card-meta {{font-size:.78rem; color:{MUTED}; margin:2px 0 8px; line-height:1.7;}}
.card-body {{font-size:.93rem; line-height:1.75; color:{INK};}}
.kv {{font-size:.84rem; line-height:1.6; margin:6px 0 0; color:{INK};}}
.kv b {{color:{MUTED}; font-weight:600; margin-right:6px;}}
.rank {{display:inline-flex; align-items:center; justify-content:center; min-width:24px; height:24px; border-radius:6px;
       background:{RAISED}; border:1px solid {BORDER}; color:{INK}; font-weight:700; font-size:.82rem; margin-right:10px; vertical-align:2px;}}

/* 事件列表（首頁 TOP 5） */
.evrow {{display:flex; gap:14px; padding:14px 2px; border-bottom:1px solid {BORDER};}}
.evrow:last-child {{border-bottom:none;}}
.evrow .r {{flex:0 0 28px; font-size:1.1rem; font-weight:700; color:{MUTED}; font-variant-numeric: tabular-nums; padding-top:1px;}}
.evrow .b {{flex:1; min-width:0;}}
.evrow .h {{font-size:1.04rem; font-weight:700; color:{INK}; line-height:1.5;}}
.evrow .m {{font-size:.76rem; color:{MUTED}; margin:3px 0 6px; line-height:1.7;}}
.evrow .x {{font-size:.9rem; line-height:1.7; color:#c7d0dc; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden;}}
.evrow .c {{margin-top:6px;}}

/* 傳導路徑（節點＋箭頭） */
.flow {{display:flex; flex-wrap:wrap; align-items:stretch; gap:6px; margin:6px 0 4px;}}
.flow .node {{background:{RAISED}; border:1px solid {BORDER}; border-radius:8px; padding:8px 12px; font-size:.86rem;
             line-height:1.5; color:{INK}; flex:1 1 0; min-width:150px;}}
.flow .node .k {{display:block; font-size:.68rem; color:{MUTED}; letter-spacing:.06em; margin-bottom:2px;}}
.flow .node.end {{border-color: rgba(91,155,213,.6);}}
.flow .arr {{align-self:center; color:{MUTED}; font-size:1rem;}}

/* 清單（主要因素、不確定因素） */
.items {{margin:0; padding:0; list-style:none;}}
.items li {{padding:8px 0; border-bottom:1px solid {BORDER}; font-size:.91rem; line-height:1.65;}}
.items li:last-child {{border-bottom:none;}}

/* 圖表標頭 */
.chart-h {{display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 10px; margin:.3rem 0 .1rem;}}
.chart-h .t {{font-size:.95rem; font-weight:700; color:{INK};}}
.chart-h .v {{font-size:.92rem; font-weight:600; font-variant-numeric: tabular-nums;}}
.chart-h .u {{font-size:.76rem; color:{MUTED};}}

/* 舊版樣式（其他頁面仍在使用） */
.card {{border:1px solid {BORDER}; border-radius:10px; padding:14px 16px; margin-bottom:12px; background:{SURFACE};}}
.kfact {{border-left:3px solid {POS}; padding-left:10px; margin:6px 0;}}
.kinfer {{border-left:3px solid {UNC}; padding-left:10px; margin:6px 0;}}
.kunconf {{border-left:3px solid {WARN}; padding-left:10px; margin:6px 0;}}

@media (max-width: 760px) {{
  .block-container {{padding-left: .9rem; padding-right: .9rem;}}
  h1 {{font-size: 1.35rem !important;}}
  .kpis, .kpis.cols4, .kpis.cols6, .kpis.cols7 {{grid-template-columns: repeat(2, minmax(0, 1fr));}}
  .kpi .v {{font-size: 1.15rem;}}
  .sec {{margin-top: 1.5rem;}}
  .flow .node {{flex-basis:100%;}}
  .evrow {{gap:8px;}}
}}
</style>
"""


def setup_page(title: str, caption: str | None = None):
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    if caption:
        st.caption(caption)


# ─── 數字格式 ───
def is_num(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v)) and not (v is pd.NaT)


def fmt(v, digits: int = 2, signed: bool = False, suffix: str = "") -> str:
    if not is_num(v):
        return "—"
    return (f"{float(v):+,.{digits}f}" if signed else f"{float(v):,.{digits}f}") + suffix


def arrow(v) -> str:
    if not is_num(v) or float(v) == 0:
        return "■"
    return "▲" if float(v) > 0 else "▼"


def color(v) -> str:
    if not is_num(v) or float(v) == 0:
        return FLAT
    return UP if float(v) > 0 else DOWN


def esc(text) -> str:
    return html.escape(str(text)) if text is not None else ""


def date_str(d, fmt_: str = "%Y-%m-%d") -> str:
    if d is None or (isinstance(d, float) and math.isnan(d)) or d is pd.NaT:
        return "不明"
    try:
        return pd.to_datetime(d).strftime(fmt_)
    except (ValueError, TypeError):
        return "不明"


def change_html(delta=None, pct=None, digits: int = 2, unit_points: str | None = None) -> str:
    """漲跌文字：▲ +583.25（+1.35%），上漲紅、下跌綠。unit_points 用在利率類（例如「個百分點」）。"""
    ref = pct if is_num(pct) else delta
    if not is_num(ref):
        return f'<span style="color:{FLAT}">—</span>'
    parts = []
    if is_num(delta):
        parts.append(fmt(delta, digits, signed=True) + (f" {unit_points}" if unit_points else ""))
    if is_num(pct):
        parts.append(f"（{fmt(pct, 2, signed=True)}%）" if parts else f"{fmt(pct, 2, signed=True)}%")
    return f'<span style="color:{color(ref)}">{arrow(ref)} {"".join(parts)}</span>'


# ─── 標籤 ───
def tag(text: str, kind: str = "") -> str:
    return f'<span class="tag {kind}">{esc(text)}</span>'


def direction_tag(direction: str | None) -> str:
    """方向標籤。「上漲／下跌」是台股漲跌（紅／綠）；「正面／負面／中性／不確定」是 AI 對影響方向的推論，
    用另一組顏色（藍／橙／灰／紫），不和漲跌紅綠混用。"""
    d = direction or ""
    if d in ("上漲", "下跌", "平盤"):
        kind, prefix = {"上漲": ("up", "▲ "), "下跌": ("down", "▼ "), "平盤": ("flat", "■ ")}[d]
    else:
        kind, prefix = {"正面": ("pos", "↗ "), "負面": ("neg", "↘ "), "中性": ("flat", "→ "),
                        "不確定": ("unc", "? ")}.get(d, ("", ""))
    return tag(f"{prefix}{d or '未標示'}", kind)


def importance_tag(n) -> str:
    n = int(n) if is_num(n) else 0
    return f'<span class="tag imp imp{n}">重要程度 {n}／5</span>'


def stars(n) -> str:
    n = int(n) if is_num(n) else 0
    return "●" * n + "○" * (5 - n)


def labelled(text: str) -> str:
    """把 AI 文字開頭的【事實】【推論】【未確認】換成統一的小標籤。"""
    t = esc(text or "")
    for key, cls in (("【事實】", "fact"), ("【推論】", "infer"), ("【未確認】", "unconf"), ("【資料不足】", "gap")):
        if t.startswith(key):
            return f'<span class="lbl {cls}">{key.strip("【】")}</span>{t[len(key):]}'
    return t


_NUM = re.compile(r"(?<![\w.])([+\-−]\d[\d,]*(?:\.\d+)?%)|(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+)(?=\s*(?:點|億元|%))")


def highlight_numbers(text: str) -> str:
    """把 AI 文字裡的漲跌幅（+2.16%／−4.40%）上色（紅漲綠跌），點數與金額加粗。輸入是已跳脫的 HTML。"""
    def rep(m):
        if m.group(1):
            v = m.group(1)
            kind = "down" if v[0] in "-−" else "up"
            return f'<span class="num {kind}">{v}</span>'
        return f'<span class="num hl">{m.group(2)}</span>'
    return _NUM.sub(rep, text)


def flow(steps: list[str], labels: list[str] | None = None) -> str:
    """傳導路徑：國際事件 → 經濟變項 → 產業 → 台股，用節點與箭頭呈現。"""
    if not steps:
        return ""
    labels = labels or ["國際事件", "經濟變項", "產業", "台股"]
    parts = []
    for i, s in enumerate(steps):
        k = labels[i] if i < len(labels) and len(steps) == len(labels) else f"第 {i + 1} 層"
        cls = "node end" if i == len(steps) - 1 else "node"
        parts.append(f'<div class="{cls}"><span class="k">{esc(k)}</span>{esc(s)}</div>')
    return '<div class="flow">' + '<span class="arr">→</span>'.join(parts) + "</div>"


def status_bar(items: list[str]):
    """頁面頂端的資料狀態列：資料日期、最後更新時間、來源。items 為已處理的 HTML。"""
    st.markdown('<div class="status">' + "".join(f"<span>{x}</span>" for x in items if x) + "</div>",
                unsafe_allow_html=True)


# ─── 版面元件 ───
def section(title: str, subtitle: str | None = None):
    st.markdown(f'<div class="sec"><div class="t">{esc(title)}</div>'
                + (f'<div class="s">{subtitle}</div>' if subtitle else "") + "</div>", unsafe_allow_html=True)


def subhead(text: str):
    st.markdown(f'<div class="subhead">{esc(text)}</div>', unsafe_allow_html=True)


def kpi(label: str, value, unit: str = "", digits: int = 2, delta=None, pct=None, note: str = "",
        unit_points: str | None = None, value_text: str | None = None) -> str:
    v = value_text if value_text is not None else fmt(value, digits)
    d = "" if (delta is None and pct is None) else f'<div class="d">{change_html(delta, pct, digits, unit_points)}</div>'
    u = f"<small>{esc(unit)}</small>" if unit and (value_text is not None or is_num(value)) else ""
    return (f'<div class="kpi"><div class="l">{esc(label)}</div><div class="v">{v}{u}</div>{d}'
            + (f'<div class="n">{note}</div>' if note else "") + "</div>")


def kpi_grid(items: list[str], compact: bool = False, cols: int | None = None):
    """指標卡排成一列；cols 指定寬螢幕的欄數（6、7 或 4），窄螢幕自動變 3 欄或 2 欄，卡片等高。"""
    cls = "kpis" + (" compact" if compact else "") + (f" cols{cols}" if cols else "")
    st.markdown(f'<div class="{cls}">{"".join(items)}</div>', unsafe_allow_html=True)


def source_line(source: str | None, when=None, unofficial: bool = False) -> str:
    parts = [f"來源：{esc(source) if source else '—'}"]
    if when is not None and not (isinstance(when, float)):
        parts.append(f"資料日期：{date_str(when)}")
    if unofficial:
        parts.append("非官方資料，僅供參考")
    return f'<div class="src">{"｜".join(parts)}</div>'


def sources_of(df: pd.DataFrame, col: str = "source") -> str:
    """列出資料表中實際出現的來源（照資料庫紀錄，不寫死）。"""
    if df is None or df.empty or col not in df.columns:
        return "—"
    return "、".join(dict.fromkeys(str(x) for x in df[col].dropna()))


def chart_header(title: str, value_html: str = "", unit: str = ""):
    st.markdown(f'<div class="chart-h"><span class="t">{esc(title)}</span>'
                + (f'<span class="v">{value_html}</span>' if value_html else "")
                + (f'<span class="u">{esc(unit)}</span>' if unit else "") + "</div>", unsafe_allow_html=True)


def var_metric(label: str, v, help: str | None = None):
    """經濟變項的指標卡：單位是 % 的（利率、殖利率、失業率）變化用「個百分點」，其他用變化率。"""
    if str(v.get("unit") or "").startswith("%"):
        d = v.get("change")
        metric(label, v["value"], help=help, delta_text=None if not is_num(d) else f"{d:+.2f} 個百分點")
    else:
        metric(label, v["value"], None, v.get("change_pct"), help=help)


def var_change_html(v) -> str:
    if str(v.get("unit") or "").startswith("%"):
        return change_html(v.get("change"), None, 2, "個百分點")
    return change_html(None, v.get("change_pct"))


def metric(label: str, value, delta=None, delta_pct=None, unit: str = "", digits: int = 2, help: str | None = None,
           delta_text: str | None = None):
    """台股慣例：漲紅跌綠（Streamlit 的 inverse 模式剛好是正值紅、負值綠）。"""
    if delta_text is None and (is_num(delta) or is_num(delta_pct)):
        delta_text = " ".join(x for x in [fmt(delta, digits, signed=True) if is_num(delta) else "",
                                          f"({fmt(delta_pct, 2, signed=True)}%)" if is_num(delta_pct) else ""] if x)
    st.metric(label, fmt(value, digits) + (f" {unit}" if unit and is_num(value) else ""), delta_text,
              delta_color="inverse", help=help)


# ─── 圖表 ───
DATE_TICKS = [  # 依可見範圍自動切換日期格式，避免 X 軸文字過密
    dict(dtickrange=[None, 86400000 * 20], value="%m/%d"),
    dict(dtickrange=[86400000 * 20, 86400000 * 200], value="%Y/%m"),
    dict(dtickrange=[86400000 * 200, None], value="%Y"),
]


def base_layout(fig: go.Figure, height: int = 320, title: str | None = None) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=12, t=36 if title else 8, b=8),
        title=dict(text=title, font=dict(size=14, color=INK), x=0, xanchor="left", y=0.98, yanchor="top") if title else None,
        font=dict(family=FONT, size=12, color=INK),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
        hoverlabel=dict(font=dict(family=FONT, size=12, color=INK), bgcolor=RAISED, bordercolor=BORDER),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(size=11, color=MUTED), bgcolor="rgba(0,0,0,0)"),
        showlegend=True,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="outside", tickcolor=GRID, nticks=7,
                     tickfont=dict(size=11, color=MUTED))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickformat=",~r", nticks=6, tickfont=dict(size=11, color=MUTED))
    return fig


def _date_axis(fig: go.Figure):
    # 不旋轉日期、最多約 6 個刻度，手機版也不會擠在一起
    fig.update_xaxes(type="date", tickformatstops=DATE_TICKS, hoverformat="%Y-%m-%d", tickangle=0, nticks=6)


def line_chart(df: pd.DataFrame, x: str, y: str, name: str, height: int = 320, title: str | None = None,
               markers: pd.DataFrame | None = None, y_title: str | None = None, unit: str = "",
               digits: int = 2) -> go.Figure:
    """單一序列折線圖，最後一點加強標示；markers（x、y、text）用來標出事件。"""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df[x], y=df[y], mode="lines", name=name, line=dict(color=ACCENT, width=2),
                             hovertemplate=f"%{{y:,.{digits}f}} {unit}<extra>{esc(name)}</extra>"))
    if not df.empty:
        fig.add_trace(go.Scatter(x=[df[x].iloc[-1]], y=[df[y].iloc[-1]], mode="markers", name="最新",
                                 marker=dict(color=ACCENT, size=8, line=dict(color=BG, width=2)), showlegend=False,
                                 hoverinfo="skip"))
    has_markers = markers is not None and not markers.empty
    if has_markers:
        fig.add_trace(go.Scatter(x=markers["x"], y=markers["y"], mode="markers", name="重大事件（重要程度 4 以上）",
                                 marker=dict(symbol="diamond", size=10, color=NEG, line=dict(color=BG, width=1.5)),
                                 text=markers["text"], hovertemplate="%{text}<extra>事件</extra>"))
    base_layout(fig, height, title)
    fig.update_layout(showlegend=has_markers)
    _date_axis(fig)
    if y_title or unit:
        fig.update_yaxes(title=dict(text=y_title or unit, font=dict(size=11, color=MUTED)))
    return fig


def change_bars(df: pd.DataFrame, x: str, y: str, name: str, height: int = 220, title: str | None = None,
                horizontal: bool = False) -> go.Figure:
    colors = [color(v) for v in df[y]]
    if horizontal:
        return sector_bars(df, x, y, height, title)
    fig = go.Figure(go.Bar(x=df[x], y=df[y], marker_color=colors, name=name, marker_line_width=0,
                           hovertemplate="%{x|%Y-%m-%d}：%{y:+.2f}%<extra></extra>"))
    fig = base_layout(fig, height, title)
    fig.update_layout(showlegend=False, bargap=0.25)
    fig.update_yaxes(ticksuffix="%", tickformat="+.0f", zeroline=True, zerolinecolor="#4a5a70")
    _date_axis(fig)
    return fig


def sector_bars(df: pd.DataFrame, label: str, value: str, height: int | None = None, title: str | None = None) -> go.Figure:
    """產業排行：水平長條、由高到低、標示 ▲▼ 與漲跌幅。"""
    d = df.sort_values(value, ascending=False)
    vals = d[value].astype(float)
    span = max(abs(vals.min()), abs(vals.max()), 0.5)
    fig = go.Figure(go.Bar(
        y=d[label], x=vals, orientation="h", marker_color=[color(v) for v in vals], marker_line_width=0,
        text=[f"{arrow(v)} {fmt(v, 2, signed=True)}%" for v in vals], textposition="outside", cliponaxis=False,
        textfont=dict(size=11, color=INK), hovertemplate="%{y}：%{x:+.2f}%<extra></extra>"))
    fig = base_layout(fig, height or max(280, 28 * len(d) + 60), title)
    fig.update_layout(hovermode="closest", showlegend=False, bargap=0.28, margin=dict(l=8, r=40, t=36 if title else 8, b=8))
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)", tickfont=dict(size=12), automargin=True,
                     tickmode="array", tickvals=list(d[label]), ticktext=list(d[label]))  # 每個產業名稱都要顯示
    fig.update_xaxes(gridcolor=GRID, ticksuffix="%", tickformat="+.1f", zeroline=True, zerolinecolor="#4a5a70",
                     range=[-span * 1.35 if vals.min() < 0 else -span * 0.08, span * 1.35 if vals.max() > 0 else span * 0.08])
    return fig


def compare_chart(series: list[tuple[str, pd.DataFrame]], height: int = 360) -> go.Figure:
    """多個變項比較：全部換算成「期初＝100」的指數，放在同一個軸上（不同單位不能直接比）。"""
    fig = go.Figure()
    for i, (name, s) in enumerate(series):
        if s.empty:
            continue
        base = s["value"].iloc[0]
        idx = s["value"] / base * 100 if base else s["value"] * float("nan")
        c = SERIES[i % len(SERIES)]
        fig.add_trace(go.Scatter(x=s["obs_date"], y=idx, mode="lines", name=name, line=dict(color=c, width=2),
                                 customdata=s["value"],
                                 hovertemplate="%{y:.1f}（原始值 %{customdata:,.2f}）<extra>" + esc(name) + "</extra>"))
        fig.add_annotation(x=s["obs_date"].iloc[-1], y=idx.iloc[-1], text=f"{idx.iloc[-1]:.1f}", showarrow=False,
                           xanchor="left", xshift=6, font=dict(size=11, color=c))
    fig.add_hline(y=100, line_dash="dot", line_color="#4a5a70", line_width=1)
    base_layout(fig, height)
    _date_axis(fig)
    fig.update_yaxes(title=dict(text="期初＝100", font=dict(size=11, color=MUTED)), tickformat=".0f")
    fig.update_layout(margin=dict(l=8, r=40, t=8, b=8))
    return fig


def plot(fig: go.Figure, key: str | None = None):
    """統一的圖表輸出：關閉 Plotly 工具列中不常用的按鈕，保留滑鼠移動顯示數值。"""
    st.plotly_chart(fig, width="stretch", key=key,
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]})


# ─── 狀態訊息 ───
def empty_state(message: str):
    st.info(message, icon=":material/info:")


def missing(what: str = "資料") -> str:
    return f'<span class="muted">{esc(what)}尚未取得</span>'


def no_backend_notice():
    st.error("網站沒有設定資料庫連線。請在 Streamlit 的 Secrets 設定 SUPABASE_URL 與 SUPABASE_ANON_KEY。")
    st.stop()
