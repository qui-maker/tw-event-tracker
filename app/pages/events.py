"""頁面二：國際重大事件（每日事件、篩選、事件詳細資訊）"""
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import ui

ui.setup_page("國際重大事件", "AI 每天早上從新聞標題辨識出的重大事件。事實都附上原始新聞；推論與未確認資訊分開標示；藍／橙標籤是 AI 推論的影響方向，不是漲跌。")
if data.backend() == "none":
    ui.no_backend_notice()

# ─── 篩選條件 ───
f1, f2, f3, f4 = st.columns([2, 2, 2, 1])
with f1:
    rng = st.date_input("分析日期區間", (date.today() - timedelta(days=14), date.today()), key="ev_range")
start, end = (rng if isinstance(rng, (list, tuple)) and len(rng) == 2 else (rng[0], rng[0]) if isinstance(rng, (list, tuple)) else (rng, rng))
ev = data.events(start, end)
if ev.empty:
    ui.empty_state("這段期間沒有事件紀錄。")
    st.stop()
all_countries = sorted({c for cs in ev["countries"] for c in (cs or [])})
with f2:
    countries = st.multiselect("國家／地區", all_countries)
with f3:
    types = st.multiselect("事件類型", sorted(ev["event_type"].unique()))
with f4:
    min_imp = st.selectbox("最低重要程度", [1, 2, 3, 4, 5], index=0)
keyword = st.text_input("關鍵字（事件名稱或摘要）", "")

view = ev[ev["importance"] >= min_imp]
if countries:
    view = view[view["countries"].apply(lambda cs: bool(set(cs or []) & set(countries)))]
if types:
    view = view[view["event_type"].isin(types)]
if keyword:
    view = view[view["name"].str.contains(keyword, case=False, na=False) | view["summary"].str.contains(keyword, case=False, na=False)]

# ─── 統計圖 ───
c1, c2 = st.columns(2)
with c1:
    cnt = view["event_type"].value_counts().reset_index()
    cnt.columns = ["type", "n"]
    fig = go.Figure(go.Bar(x=cnt["n"], y=cnt["type"], orientation="h", marker_color=ui.ACCENT,
                           text=cnt["n"], textposition="outside", hovertemplate="%{y}：%{x} 則<extra></extra>"))
    ui.chart_header("事件類型次數", unit="則")
    fig = ui.base_layout(fig, 300)
    fig.update_layout(showlegend=False, hovermode="closest", margin=dict(l=8, r=30, t=8, b=8))
    fig.update_traces(textfont=dict(color=ui.INK))
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)", automargin=True,
                     tickmode="array", tickvals=list(cnt["type"]), ticktext=list(cnt["type"]))  # 每個類型都要顯示
    ui.plot(fig, key="ev_types")
with c2:
    fig = go.Figure()
    for i, (t, g) in enumerate(view.groupby("event_type")):
        fig.add_trace(go.Scatter(x=g["analysis_date"], y=g["importance"], mode="markers", name=t,
                                 marker=dict(size=10, color=ui.SERIES[i % len(ui.SERIES)], line=dict(color=ui.BG, width=1)),
                                 text=g["name"], hovertemplate="%{x|%m/%d}｜重要程度 %{y}<br>%{text}<extra></extra>"))
    ui.chart_header("事件時間軸", unit="橫軸：分析日期・縱軸：重要程度")
    fig = ui.base_layout(fig, 300)
    fig.update_layout(hovermode="closest")
    fig.update_yaxes(range=[0.5, 5.5], dtick=1)
    ui._date_axis(fig)
    ui.plot(fig, key="ev_timeline")

st.caption(f"共 {len(view)} 則事件（{start} ～ {end}）")

# ─── 事件列表與詳細資訊 ───
defs = data.variables()
varnames = dict(zip(defs["code"], defs["name"])) if not defs.empty else {}
qp_id = st.query_params.get("event") or st.session_state.pop("event_id", None)
ids = view["id"].tolist()
if qp_id and qp_id not in ids:
    extra = data.events(date(2000, 1, 1))
    extra = extra[extra["id"] == qp_id]
    if not extra.empty:
        view = pd.concat([extra, view])
        ids = view["id"].tolist()
labels = {r["id"]: f"{r['analysis_date']:%m/%d}｜{r['name']}（{r['event_type']}，重要程度 {r['importance']}）" for _, r in view.iterrows()}
sel = st.selectbox("選擇事件看詳細資訊", ids, index=ids.index(qp_id) if qp_id in ids else 0, format_func=lambda i: labels[i])
st.query_params["event"] = sel
e = view[view["id"] == sel].iloc[0]

# ─── 事件詳細資訊（資訊層級：基本資料 → 摘要 → 影響對象 → 變項 → 傳導路徑 → 產業 → 企業 → 可能影響 → AI 分析 → 來源） ───
def block(title: str, body: str, note: str = ""):
    st.markdown(f"<div class='overline' style='margin-top:14px'>{title}</div><div class='card-body'>{body}</div>"
                + (f"<div class='src'>{note}</div>" if note else ""), unsafe_allow_html=True)


with st.container(border=True, key="card-event-detail"):
    # 1. 事件基本資料
    st.markdown(f"<div class='card-title' style='font-size:1.25rem'>{ui.esc(e['name'])}</div>"
                + ui.tag(e["event_type"]) + ui.importance_tag(e["importance"])
                + (ui.tag("後續發展", "warn") if e["status"] == "update" else ""), unsafe_allow_html=True)
    occ = "不明" if pd.isna(e["occurred_date"]) else e["occurred_date"].strftime("%Y-%m-%d")
    first = "—" if pd.isna(e["first_published_at"]) else e["first_published_at"].strftime("%Y-%m-%d %H:%M")
    chain = (f"・延續自 <a href='?event={ui.esc(e['related_event_id'])}' target='_self'>{ui.esc(e['related_event_id'])}</a>"
             if e["related_event_id"] else "")
    st.markdown(f"<div class='card-meta'>{ui.esc(e['id'])}・事件發生 {occ}・首則新聞發布（台北）{first}"
                f"・AI 分析 {e['created_at']:%Y-%m-%d %H:%M}{chain}</div>", unsafe_allow_html=True)
    # 2. 事件摘要
    block("① 事件摘要", ui.esc(e["summary"] or "—"), f"重要程度理由：{ui.esc(e['importance_reason'] or '—')}")
    # 3. 影響國家、機構及企業
    block("② 涉及國家、機構與企業", f"<b class='muted'>國家／地區</b>　{ui.esc('、'.join(e['countries'] or []) or '—')}<br>"
          f"<b class='muted'>機構與企業</b>　{ui.esc('、'.join(e['actors'] or []) or '—')}")
    # 4. 影響變數
    vlinks = "".join(f"<a href='variables?var={ui.esc(v)}' target='_self'>{ui.tag(varnames.get(v, v))}</a>"
                     for v in e["affected_variables"] or [])
    block("③ 可能影響的經濟變項", vlinks or "—", "點變項名稱可看該變項的走勢與來源")
    # 5. 傳導路徑
    block("④ 影響傳導路徑（AI 推論）", ui.flow(list(e["pathway"] or [])) or "—",
          "由左到右：國際事件 → 經濟變項 → 產業 → 台股；這是市場反應前寫下的推論，可能錯誤")
    # 6、7. 相關台灣產業與企業
    block("⑤ 相關台灣產業", "".join(ui.tag(x) for x in e["affected_industries"] or []) or "—")
    block("⑥ 相關台灣企業", "<span class='muted'>尚未分析：網站主系統第一版的研究範圍是大盤與產業；"
          "個股層級的預測與評估可看「研究日誌」頁（Claude 每日排程的 18 檔觀察清單）。</span>")
    # 8. 對台股的可能影響（推論）＋ 事後同期觀察（事實，與推論分開）
    tx_after = data.index_series("TAIEX", e["analysis_date"].date())
    after = ""
    if not tx_after.empty:
        r0 = tx_after.iloc[0]
        after = (f"<br><span class='lbl fact'>事後觀察</span>分析日之後第一個交易日 {r0['trade_date']:%Y-%m-%d} 加權指數 "
                 f"{ui.change_html(r0['change'], r0['change_pct'])}<span class='src'>（{ui.esc(r0['source'])}；同期變化，不代表因果）</span>")
    block("⑦ 對台股大盤的可能影響", f"<span class='lbl impact'>可能影響</span>{ui.direction_tag(e['direction'])}"
          "<span class='src'>AI 推論的方向，不是已發生的市場結果</span>" + after)

# 9. AI 分析與研究觀察：事實、推論、未確認、資料不足分開
ui.section("AI 分析與研究觀察", "【事實】都附新聞編號；【推論】是 AI 的判斷；【未確認】是傳聞或單一來源；資料不足的地方另外列出")
a, b = st.columns(2, gap="medium")
with a:
    with st.container(border=True, key="card-ev-facts"):
        st.markdown("<div class='overline'>已確認的事件事實</div>", unsafe_allow_html=True)
        facts = e["facts"] or []
        st.markdown("<ul class='items'>" + ("".join(
            f"<li>{ui.labelled('【事實】' + f['text'])}<span class='src'>　新聞 {', '.join(map(str, f['news_ids']))}</span></li>"
            for f in facts) or "<li class='muted'>—</li>") + "</ul>", unsafe_allow_html=True)
    with st.container(border=True, key="card-ev-unconf"):
        st.markdown("<div class='overline'>尚不確定的因素</div>", unsafe_allow_html=True)
        rows = [f"<li>{ui.labelled('【未確認】' + x)}</li>" for x in e["unconfirmed"] or []]
        rows += [f"<li>{ui.labelled('【資料不足】' + x)}</li>" for x in e["data_gaps"] or []]
        st.markdown("<ul class='items'>" + ("".join(rows) or "<li class='muted'>—</li>") + "</ul>", unsafe_allow_html=True)
with b:
    with st.container(border=True, key="card-ev-infer"):
        st.markdown("<div class='overline'>AI 推論</div>", unsafe_allow_html=True)
        st.markdown("<ul class='items'>" + ("".join(f"<li>{ui.labelled('【推論】' + x)}</li>" for x in e["inferences"] or [])
                                             or "<li class='muted'>—</li>") + "</ul>", unsafe_allow_html=True)
        st.markdown("<div class='src'>推論與傳導路徑都是在市場反應之前寫下的；實際結果請看「事件關聯分析」頁。</div>",
                    unsafe_allow_html=True)

# 10. 原始資料來源
ui.section("原始資料來源")
nw = data.event_news(sel)
if nw.empty:
    st.caption("沒有對應的新聞紀錄。")
else:
    st.markdown("<ul class='items'>" + "".join(
        f"<li>〔{n['id']}〕<a href='{ui.esc(n['url'])}' target='_blank' rel='noopener'>{ui.esc(n['title'])}</a><br>"
        f"<span class='src'>{ui.esc(n['source_name'] or '')}｜{ui.esc(n['country'] or '')}｜發布 "
        f"{'時間不明' if pd.isna(n['published_at']) else n['published_at'].strftime('%Y-%m-%d %H:%M')}｜{ui.esc(n['collector'])}</span></li>"
        for _, n in nw.iterrows()) + "</ul>", unsafe_allow_html=True)
st.caption(f"AI 模型：{e['model'] or '—'}｜提示詞版本：{e['prompt_version'] or '—'}")
