"""保持網站喚醒：用瀏覽器打開網站；如果出現 Streamlit 的休眠畫面，就按「喚醒」按鈕，等網站載入完成。

Streamlit Community Cloud 的免費網站一段時間沒有人瀏覽會休眠，下一個訪客要手動按按鈕、等約 1 分鐘。
單純用程式送出網址請求不算瀏覽，所以要用真的瀏覽器打開（決策紀錄 #58）。

執行：python scripts/keep_awake.py
"""
import sys

from playwright.sync_api import sync_playwright

URL = "https://tw-event-tracker.streamlit.app/"
WAKE_TEXT = "get this app back up"
APP_TEXT = "台股市場概況"  # 首頁一定會出現的區塊標題


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(8_000)
        button = page.get_by_role("button", name=WAKE_TEXT)
        if button.count():
            print("網站在休眠中，按下喚醒按鈕")
            button.first.click()
            page.wait_for_timeout(5_000)
        else:
            print("網站沒有休眠")
        # 網站內容在 iframe 裡；最多等 3 分鐘讓網站開完
        for _ in range(36):
            for frame in page.frames:
                try:
                    if APP_TEXT in frame.inner_text("body", timeout=2_000):
                        print("網站已正常顯示")
                        browser.close()
                        return 0
                except Exception:  # noqa: BLE001
                    pass
            page.wait_for_timeout(5_000)
        print("3 分鐘內沒有看到網站內容，可能正在重新部署或發生錯誤")
        browser.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
