"""頁面三：台股市場追蹤（大盤、產業、個股）"""
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import ui
from grading_view import abs_label, rel_label, z_value

ui.setup_page("台股市場追蹤")
if data.backend() == "none":
    ui.no_backend_notice()
last = data.latest_trade_date()
if not last:
    ui.empty_state("還沒有台股資料。")
    st.stop()

runs = data.runs(3)
upd = "" if runs.empty else f"最後更新 <b>{runs.iloc[0]['started_at']:%m/%d %H:%M}</b>"
ui.status_bar([f"資料日期 <b>{last:%Y-%m-%d}（{'一二三四五六日'[last.weekday()]}）收盤</b>", upd,
               "加權指數與成交金額：證交所 FMTQIK（唯一口徑）", "類股、漲跌家數、個股：證交所 MI_INDEX", "上櫃：櫃買中心 OpenAPI"])

# ─── 主要市場指標（頁面上方，台股慣例紅漲綠跌） ───
RANGES = {"1 個月": 31, "3 個月": 92, "6 個月": 183, "1 年": 366, "3 年": 1100}
hist = data.index_series("TAIEX", last - timedelta(days=1140))
hist["z"] = [z_value(hist["change_pct"], i) for i in range(len(hist))]
row = hist.iloc[-1]
br_all = data.breadth(last - timedelta(days=1140))
fl_all = data.flows(last - timedelta(days=1140))
b0 = br_all[br_all["trade_date"].dt.date == last] if not br_all.empty else pd.DataFrame()
fx_all = (fl_all[fl_all["investor"].str.contains("外資及陸資", na=False)].groupby("trade_date")["net"].sum().reset_index()
          if not fl_all.empty else pd.DataFrame(columns=["trade_date", "net"]))
f0 = fx_all[fx_all["trade_date"].dt.date == last]
tp_last = data.index_series("TPEX", last - timedelta(days=10))
t0 = tp_last[tp_last["trade_date"].dt.date == last] if not tp_last.empty else pd.DataFrame()
pct = row["change_pct"]
note = f"{row['source']}・{last:%m/%d}"
fnet = None if f0.empty else float(f0.iloc[0]["net"]) / 1e8
ui.kpi_grid([
    ui.kpi("加權指數", row["close"], "點", 2, note=note),
    ui.kpi("漲跌點數", None, value_text=f'<span style="color:{ui.color(row["change"])}">{ui.arrow(row["change"])} {ui.fmt(row["change"], 2, True)}</span>',
           note=note),
    ui.kpi("漲跌幅", None, value_text=f'<span style="color:{ui.color(pct)}">{ui.fmt(pct, 2, True)}%</span>',
           note=f"{abs_label(pct)}・相對近 20 日 {rel_label(row['z'])}"),
    ui.kpi("成交金額", row["trade_value"] / 1e8 if ui.is_num(row["trade_value"]) else None, "億元", 0, note=note),
    ui.kpi("上市漲／跌／平", None, value_text=ui.missing() if b0.empty else
           f'<span style="color:{ui.UP}">{int(b0.iloc[0]["advances"])}</span><span class="muted">／</span>'
           f'<span style="color:{ui.DOWN}">{int(b0.iloc[0]["declines"])}</span><span class="muted">／{int(b0.iloc[0]["unchanged"] or 0)}</span>',
           note="證交所 MI_INDEX"),
    ui.kpi("外資買賣超", fnet, "億元", value_text=ui.missing() if fnet is None else
           f'<span style="color:{ui.color(fnet)}">{ui.fmt(fnet, 2, True)}</span>', note="證交所 BFI82U"),
    ui.kpi("櫃買指數", None if t0.empty else t0.iloc[0]["close"], "點", 2, None, None if t0.empty else t0.iloc[0]["change_pct"],
           "" if t0.empty else f"{t0.iloc[0]['source']}・{last:%m/%d}", value_text=ui.missing() if t0.empty else None),
], cols=7)

tab1, tab2, tab3 = st.tabs(["大盤", "產業", "個股"])

with tab1:
    h1, h2 = st.columns([3, 2], vertical_alignment="bottom")
    h1.markdown(f"<div class='chart-h'><span class='t'>發行量加權股價指數</span><span class='u'>點・收盤・{ui.esc(row['source'])}</span></div>",
                unsafe_allow_html=True)
    with h2:
        pick = st.segmented_control("觀察期間", list(RANGES), default="6 個月", key="mk_range", label_visibility="collapsed")
    start = last - timedelta(days=RANGES[pick or "6 個月"])
    tx = hist[hist["trade_date"].dt.date >= start].copy()
    ui.plot(ui.line_chart(tx, "trade_date", "close", "加權指數", 300, None, unit="點"), key="mk_main")
    st.markdown(ui.source_line(ui.sources_of(tx), last) , unsafe_allow_html=True)

    # 底部統計圖表：兩欄，每張都有分類標題、單位與來源
    br = br_all[br_all["trade_date"].dt.date >= start] if not br_all.empty else br_all
    fx = fx_all[fx_all["trade_date"].dt.date >= start]
    g = st.columns(2, gap="large")
    with g[0]:
        ui.chart_header("每日漲跌幅", unit="%・紅＝上漲、綠＝下跌")
        ui.plot(ui.change_bars(tx, "trade_date", "change_pct", "漲跌幅", 260), key="mk_pct")
    with g[1]:
        ui.chart_header("成交金額", unit="億元・證交所 FMTQIK")
        fig = go.Figure(go.Bar(x=tx["trade_date"], y=tx["trade_value"] / 1e8, marker_color=ui.ACCENT, marker_line_width=0,
                               name="成交金額", hovertemplate="%{x|%Y-%m-%d}：%{y:,.0f} 億元<extra></extra>"))
        fig = ui.base_layout(fig, 260)
        fig.update_layout(showlegend=False, bargap=0.25)
        ui._date_axis(fig)
        ui.plot(fig, key="mk_value")
    g = st.columns(2, gap="large")
    with g[0]:
        ui.chart_header("上市漲跌家數", unit="家・證交所 MI_INDEX")
        if br.empty:
            st.markdown(ui.missing("漲跌家數"), unsafe_allow_html=True)
        else:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=br["trade_date"], y=br["advances"], name="上漲", marker_color=ui.UP, marker_line_width=0,
                                 hovertemplate="%{x|%Y-%m-%d} 上漲 %{y:,} 家<extra></extra>"))
            fig.add_trace(go.Bar(x=br["trade_date"], y=-br["declines"], name="下跌", marker_color=ui.DOWN, marker_line_width=0,
                                 customdata=br["declines"], hovertemplate="%{x|%Y-%m-%d} 下跌 %{customdata:,} 家<extra></extra>"))
            fig = ui.base_layout(fig, 260)
            fig.update_layout(barmode="relative", bargap=0.25, hovermode="closest")
            fig.update_yaxes(tickformat="~s")
            ui._date_axis(fig)
            ui.plot(fig, key="mk_breadth")
            st.markdown("<div class='src'>下跌家數畫在零軸以下；類股與家數資料從系統上線（2026-11-12）開始累積。</div>", unsafe_allow_html=True)
    with g[1]:
        ui.chart_header("外資買賣超", unit="億元・證交所 BFI82U")
        if fx.empty:
            st.markdown(ui.missing("外資買賣超"), unsafe_allow_html=True)
        else:
            vals = fx["net"].astype(float) / 1e8
            fig = go.Figure(go.Bar(x=fx["trade_date"], y=vals, marker_color=[ui.color(v) for v in vals], marker_line_width=0,
                                   hovertemplate="%{x|%Y-%m-%d}：%{y:+,.2f} 億元<extra></extra>"))
            fig = ui.base_layout(fig, 260)
            fig.update_layout(showlegend=False, bargap=0.25)
            fig.update_yaxes(zeroline=True, zerolinecolor="#4a5a70")
            ui._date_axis(fig)
            ui.plot(fig, key="mk_flows")

    ui.subhead("最近 10 個交易日")
    recent = tx.tail(10).iloc[::-1].copy()
    br = data.breadth(last - timedelta(days=20))
    fl = data.flows(last - timedelta(days=20))
    table = pd.DataFrame({
        "日期": recent["trade_date"].dt.strftime("%Y-%m-%d"),
        "收盤": recent["close"].map(lambda v: ui.fmt(v)),
        "漲跌": recent["change"].map(lambda v: ui.fmt(v, 2, True)),
        "漲跌幅": recent["change_pct"].map(lambda v: f"{ui.arrow(v)} {ui.fmt(v, 2, True)}%"),
        "幅度等級": recent["change_pct"].map(abs_label),
        "相對近 20 日": recent["z"].map(rel_label),
        "成交金額（億元）": (recent["trade_value"] / 1e8).map(lambda v: ui.fmt(v, 0)),
    })
    if not br.empty:
        b = br.assign(日期=br["trade_date"].dt.strftime("%Y-%m-%d"))[["日期", "advances", "declines"]]
        table = table.merge(b.rename(columns={"advances": "上漲家數", "declines": "下跌家數"}), on="日期", how="left")
    if not fl.empty:
        fx = fl[fl["investor"].str.contains("外資及陸資", na=False)].groupby("trade_date")["net"].sum().reset_index()
        fx["日期"] = fx["trade_date"].dt.strftime("%Y-%m-%d")
        fx["外資買賣超（億元）"] = (fx["net"] / 1e8).map(lambda v: ui.fmt(v, 2, True))
        table = table.merge(fx[["日期", "外資買賣超（億元）"]], on="日期", how="left")
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("幅度等級與相對波動依「決策紀錄 v1」計算：絕對幅度分五級；相對波動＝當日漲跌幅 ÷ 前 20 個交易日標準差。")

    tp = data.index_series("TPEX", start)
    ui.subhead("上櫃市場（櫃買指數）")
    if tp.empty:
        ui.empty_state("還沒有櫃買指數資料（櫃買中心 API 只提供最新一天，會從系統上線後開始累積）。")
    else:
        ui.plot(ui.line_chart(tp, "trade_date", "close", "櫃買指數", 260, None, unit="點"), key="mk_tpex")
        st.markdown(ui.source_line(tp.iloc[-1]["source"], tp.iloc[-1]["trade_date"]), unsafe_allow_html=True)

with tab2:
    sec = data.indices_on(last)
    sec = sec[sec["index_code"].str.startswith("IDX_")].dropna(subset=["change_pct"]).sort_values("change_pct", ascending=False)
    if sec.empty:
        ui.empty_state("這一天沒有類股指數資料。")
    else:
        sec["label"] = sec["name"].str.replace("類指數", "")
        ui.chart_header(f"類股指數漲跌幅（{last:%Y-%m-%d}）", unit=f"%・共 {len(sec)} 類・由高到低・紅＝上漲、綠＝下跌")
        ui.plot(ui.sector_bars(sec, "label", "change_pct"), key="mk_sectors")
        st.markdown(ui.source_line(ui.sources_of(sec), last), unsafe_allow_html=True)
        name = st.selectbox("看單一類股的歷史走勢", sec["name"].tolist())
        code = sec[sec["name"] == name].iloc[0]["index_code"]
        shist = data.index_series(code, last - timedelta(days=366))
        if len(shist) < 5:
            st.caption("類股指數從系統上線後才開始逐日累積，目前資料天數還不多。")
        ui.plot(ui.line_chart(shist, "trade_date", "close", name, 280, None, unit="點"), key="mk_sector_hist")

with tab3:
    stk = data.stocks()
    if stk.empty:
        ui.empty_state("還沒有個股資料（晚班執行後會出現）。")
        st.stop()
    st.info("第一版研究範圍是大盤：個股頁提供行情、重大訊息與相關新聞查詢；個股層級的 AI 影響分析尚未完成。")
    q = st.text_input("搜尋股票代號或名稱", "2330")
    hits = stk[stk["code"].str.contains(q, na=False) | stk["name"].str.contains(q, na=False)] if q else stk.head(50)
    if hits.empty:
        st.warning("找不到符合的股票。")
        st.stop()
    choice = st.selectbox("選擇股票", hits["code"].tolist(),
                          format_func=lambda c: f"{c} {hits.set_index('code').loc[c, 'name']}（{hits.set_index('code').loc[c, 'market']}）")
    info = stk.set_index("code").loc[choice]
    s = data.stock_series(choice)
    st.markdown(f"### {choice} {info['name']}")
    st.caption(f"市場：{'上市' if info['market'] == 'TWSE' else '上櫃' if info['market'] == 'TPEX' else info['market']}｜所屬產業：{info['industry'] or '尚未建立產業分類'}")
    if s.empty:
        ui.empty_state("沒有這檔股票的行情資料。")
    else:
        lr = s.iloc[-1]
        k = st.columns(4)
        with k[0]:
            ui.metric("收盤價（元）", lr["close"], lr["change"], lr["change_pct"])
        with k[1]:
            ui.metric("成交股數（張）", (lr["volume"] or 0) / 1000 if ui.is_num(lr["volume"]) else None, digits=0)
        with k[2]:
            ui.metric("成交金額（億元）", (lr["value"] or 0) / 1e8 if ui.is_num(lr["value"]) else None)
        with k[3]:
            st.markdown(f"**資料日期**<br>{lr['trade_date']:%Y-%m-%d}<br><span class='src'>{lr['source']}</span>", unsafe_allow_html=True)
        ui.chart_header("歷史收盤價", unit="元")
        ui.plot(ui.line_chart(s, "trade_date", "close", "收盤價", 280, None, unit="元"), key="mk_stock")
        fig = go.Figure(go.Bar(x=s["trade_date"], y=s["volume"] / 1000, marker_color=ui.ACCENT,
                               hovertemplate="%{x|%Y-%m-%d}：%{y:,.0f} 張<extra></extra>"))
        ui.chart_header("成交量", unit="張")
        fig = ui.base_layout(fig, 200)
        fig.update_layout(showlegend=False)
        ui._date_axis(fig)
        ui.plot(fig, key="mk_stock_vol")
        st.caption("個股行情從系統上線後逐日累積。")
    ui.subhead("公司重大訊息")
    an = data.announcements(choice)
    if an.empty:
        st.caption("沒有重大訊息紀錄（目前只蒐集上市公司）。")
    else:
        st.dataframe(an[["announce_date", "announce_time", "subject"]].rename(columns={"announce_date": "日期", "announce_time": "時間", "subject": "主旨"}),
                     hide_index=True, width="stretch")
    ui.subhead("相關新聞（標題含公司名稱）")
    nw = data.news(date.today() - timedelta(days=30), keyword=str(info["name"]), limit=30)
    if nw.empty:
        st.caption("近 30 天沒有標題含公司名稱的新聞。國際新聞多為英文標題，可改用英文名稱在「歷史資料」頁搜尋。")
    else:
        for _, n in nw.iterrows():
            st.markdown(f"- [{n['title']}]({n['url']})　<span class='src'>{n['source_name'] or ''}</span>", unsafe_allow_html=True)
    ui.subhead("相關國際事件")
    st.caption("尚未完成：第一版的事件分析只到大盤與產業層級。")
