"""網站入口。執行：streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

import streamlit as st

# 讓網站可以讀取 tracker/config.py 的共用設定（例如證交所類股清單）；網站不會執行任何寫入程式
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

st.set_page_config(page_title="台股與世界重大事件追蹤器", page_icon="📈", layout="wide")

# 頁面順序與網址（url_path）不變；圖示由 icons.NAV_ICONS 依 url_path 對應
pages = [
    st.Page("pages/dashboard.py", title="首頁", url_path="dashboard", default=True),
    st.Page("pages/events.py", title="國際重大事件", url_path="events"),
    st.Page("pages/market.py", title="台股市場追蹤", url_path="market"),
    st.Page("pages/variables.py", title="國際經濟變項", url_path="variables"),
    st.Page("pages/relations.py", title="事件關聯分析", url_path="relations"),
    st.Page("pages/history.py", title="歷史資料與報告", url_path="history"),
    st.Page("pages/research.py", title="研究日誌", url_path="research"),
    st.Page("pages/ask.py", title="AI 問答", url_path="ask"),
]
nav = st.navigation(pages, position="top")
# 導覽列圖示：不用 Emoji，改用 Lucide 線條圖示（對應表與樣式在 app/icons.py）
import icons  # noqa: E402
st.html(icons.nav_css())

with st.sidebar:
    st.markdown("### 台股與世界重大事件追蹤器")
    st.caption("研究與資料分析工具，不是投資建議。AI 的判斷是事前推論，相關不等於因果。")
    # AI 問答放在側邊欄，每一頁都可以隨時發問；在全頁問答頁時不重複顯示
    if nav.url_path != "ask":
        st.divider()
        import ai_chat
        ai_chat.render("sidebar")
    st.divider()
    st.caption("資料每天自動更新：台北時間約 06:15～07:00（國際新聞與 AI 開盤前判斷，08:00 前後有備援）、交易日約 15:30～16:30（台股收盤與日報），18:30 前後再補抓一次較晚公布的資料。實際時間依 GitHub 排程而定。")

nav.run()
