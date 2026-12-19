"""研究日誌：Claude 每日排程（台北 07:48）寫下的日報、週報、月報與事前預測。"""
import pandas as pd
import streamlit as st

import research_log as rl
import ui

ui.setup_page("研究日誌", "Claude 每天早上 07:48 用網路搜尋與多來源核對寫下的研究紀錄。這是另一套方法，和其他頁面的命中率不能直接比較。")

cov = rl.coverage()
if not cov["daily"] and not cov["weekly"] and not cov["monthly"]:
    ui.empty_state("研究日誌還沒有同步到網站。")
    st.stop()

with st.container(key="panel-method"):
    st.markdown(
        '<div class="card-body"><b>和網站主系統的差別</b>（決策紀錄 #7）<br>'
        "・資料：網路搜尋＋證交所官方資料，每個數字盡量用兩個來源核對，並標示驗證狀態。<br>"
        "・預測對象：加權指數、類股指數，以及 18 檔觀察清單個股（主系統只判斷加權指數）。<br>"
        "・判定：指數漲跌幅在 ±0.3% 內、個股超額報酬在 ±1% 內視為「中性」（主系統不設中性區）。<br>"
        "・編號 EV-、IM- 與主系統的事件編號格式相同，但兩者互不相關。</div>"
        f'<div class="src" style="margin-top:8px">網站目前有：日報 {cov["daily"]} 份'
        + (f"（{cov['first']}～{cov['last']}）" if cov["first"] else "")
        + f"、週報 {cov['weekly']} 份、月報 {cov['monthly']} 份、結構化資料 {cov['data']} 份。"
        "11/13～12/18 的日報原本存在 claude.ai 的 Project，正由排程每天搬幾份過來；還沒搬到的可以先看週報、月報。</div>",
        unsafe_allow_html=True)

# ─── 最新累計命中率（排程自己計算） ───
latest = rl.reports("daily")
if latest:
    md = rl.read(latest[0][1])
    line = rl.cumulative_line(md)
    ui.section("最新累計命中率", f"取自 {latest[0][0]} 日報，排程自行計算；同一天的多筆預測高度相關，命中不代表因果")
    if line:
        st.markdown(f'<div class="card-body">{ui.esc(line)}</div>', unsafe_allow_html=True)
    else:
        st.markdown(ui.missing("最新日報中的累計命中率"), unsafe_allow_html=True)

# ─── 報告閱讀 ───
ui.section("報告")
tabs = st.tabs([f"{name}（{len(rl.reports(kind))}）" for kind, name in rl.KINDS.items()] + ["事前預測紀錄"])
for tab, (kind, name) in zip(tabs, rl.KINDS.items()):
    with tab:
        items = rl.reports(kind)
        if not items:
            ui.empty_state(f"還沒有{name}同步到網站。")
            continue
        pick = st.selectbox(f"選擇{name}", [s for s, _ in items], key=f"rl_{kind}")
        text = rl.read(dict(items)[pick])
        head = rl.header_line(text)
        if head:
            st.markdown(f'<div class="src">{ui.esc(head)}｜檔案 research_log/reports/{kind}/{pick}.md</div>',
                        unsafe_allow_html=True)
        with st.container(key=f"card-rl-{kind}", border=True):
            st.markdown(text)

with tabs[-1]:
    df = rl.predictions_and_results()
    if df.empty:
        ui.empty_state("結構化資料（JSON）還沒有同步到網站。之後每天的預測與評估會自動出現在這裡；"
                       "在那之前，每份日報第 7 節都有當天的預測表與評估表。")
    else:
        judged = df[df["結果"].isin(["命中", "未命中"])]
        if not judged.empty:
            by = judged.groupby("層級")["結果"].agg(lambda s: f"{(s == '命中').sum()}/{len(s)}")
            ui.kpi_grid([ui.kpi(f"{k} 層", None, value_text=v, note="命中／可判定") for k, v in by.items()]
                        + [ui.kpi("合計", None, value_text=f"{(judged['結果'] == '命中').sum()}/{len(judged)}",
                                  note=f"依網站已同步的 {cov['data']} 份資料計算")], compact=True)
        show = df[["目標交易日", "impact_id", "層級", "標的", "方向", "信心", "結果", "實際"]]
        st.dataframe(show, hide_index=True, width="stretch")
        with st.expander("每筆預測的理由"):
            for r in df.head(60).itertuples():
                st.markdown(f"**{r.impact_id}｜{r.標的}｜{r.方向}（信心 {r.信心}）**　{r.結果}")
                st.caption(r.理由 or "—")

st.markdown('<div class="src" style="margin-top:2rem">本頁內容為研究紀錄，非投資建議。紀錄只新增、不修改；'
            "原始檔案在 GitHub repo 的 research_log/ 資料夾。</div>", unsafe_allow_html=True)
