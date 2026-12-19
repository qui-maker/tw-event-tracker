"""Lucide 線條圖示（https://lucide.dev，ISC 授權，原始檔在 app/static/lucide/）。

導覽列不用 Emoji：st.Page 不設定 icon，改用 CSS 在每個導覽連結前面畫出 Lucide 圖示
（以 SVG 當遮罩、背景色當線條顏色，所以可以統一控制顏色；線條粗細改成 1.8）。
導覽連結只能用網址辨認是哪一頁，所以圖示對應寫在 NAV_ICONS（鍵是 st.Page 的 url_path）。
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

ICON_DIR = Path(__file__).resolve().parent / "static" / "lucide"
STROKE = 1.8
SIZE = 18           # 17～19px
COLOR = "#C4CDD8"   # 未選取
ACTIVE = "#FFFFFF"  # 目前所在頁面

# url_path → Lucide 圖示名稱（頁面順序與 streamlit_app.py 相同）
NAV_ICONS = {
    "dashboard": "house",
    "events": "globe",
    "market": "chart-no-axes-combined",
    "variables": "chart-column-increasing",
    "relations": "link",
    "history": "folder-clock",
    "research": "notebook-pen",
    "ask": "message-circle",
}


@lru_cache(maxsize=None)
def _svg_source(name: str, stroke: float = STROKE) -> str:
    """讀取 Lucide 原始 SVG，去掉註解與 class，把線條粗細改成 stroke。"""
    text = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r'\s+class="[^"]*"', "", text)
    text = re.sub(r'stroke-width="[^"]*"', f'stroke-width="{stroke}"', text)
    return re.sub(r"\s+", " ", text).replace("> <", "><").strip()


def svg(name: str, size: int = SIZE, color: str = "currentColor", stroke: float = STROKE) -> str:
    """直接放在 HTML 裡的圖示（例如區塊標題），線條顏色預設跟著文字。"""
    s = _svg_source(name, stroke)
    s = re.sub(r'width="\d+"', f'width="{size}"', s, count=1)
    s = re.sub(r'height="\d+"', f'height="{size}"', s, count=1)
    s = s.replace('stroke="currentColor"', f'stroke="{color}"')
    return s.replace("<svg", '<svg aria-hidden="true" style="vertical-align:-3px;flex:none"', 1)


def _mask_url(name: str) -> str:
    # 遮罩只看形狀，線條用黑色即可；實際顏色由 background-color 決定
    s = _svg_source(name).replace('stroke="currentColor"', 'stroke="#000"')
    return f'url("data:image/svg+xml,{quote(s)}")'


def nav_css() -> str:
    """導覽列樣式：Lucide 圖示、選取狀態、滑過效果、窄螢幕時的間距。"""
    links = 'a[data-testid="stTopNavLink"]', 'a[data-testid="stTopNavDropdownLink"]'
    rules = []
    for path, name in NAV_ICONS.items():
        ends = [f"/{path}"] + (["/"] if path == "dashboard" else [])  # 首頁的網址是網站根目錄
        sel = ", ".join(f'{a}[href$="{e}"]::before' for a in links for e in ends)
        rules.append(f"{sel} {{-webkit-mask-image: {_mask_url(name)}; mask-image: {_mask_url(name)};}}")
    return f"""
<style>
/* 導覽列：Lucide 線條圖示（app/icons.py） */
[data-testid="stTopNav"] {{gap: 2px;}}
{links[0]}, {links[1]} {{gap: 8px !important; border-radius: 7px !important; padding: 0 10px !important;
  color: {COLOR} !important; background: transparent !important; transition: background-color .15s ease;}}
{links[0]} p, {links[1]} p {{color: inherit !important; font-size: .9rem;}}
{links[0]}:hover, {links[1]}:hover {{background: rgba(150, 174, 204, .10) !important;}}
{links[0]}[aria-current="page"], {links[1]}[aria-current="page"] {{background: rgba(150, 174, 204, .20) !important; color: {ACTIVE} !important;}}
{links[0]}::before, {links[1]}::before {{content: ""; flex: 0 0 {SIZE}px; width: {SIZE}px; height: {SIZE}px;
  background-color: {COLOR}; -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat;
  -webkit-mask-size: contain; mask-size: contain; -webkit-mask-position: center; mask-position: center;}}
{links[0]}[aria-current="page"]::before, {links[1]}[aria-current="page"]::before,
{links[0]}:hover::before, {links[1]}:hover::before {{background-color: {ACTIVE};}}
{chr(10).join(rules)}
@media (max-width: 760px) {{ {links[0]} {{padding: 0 8px !important;}} }}
</style>
"""
