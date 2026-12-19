"""不需要網路與資料庫的單元測試。執行：pytest tests/test_units.py"""
from datetime import date

import pytest

from tracker.analysis.grading import abs_grade, direction, rel_label, z_score
from tracker.utils import roc_to_date, sign_from_html, title_fingerprint, to_number


def test_dates():
    assert roc_to_date("1151112") == date(2026, 11, 12)
    assert roc_to_date("115/11/12") == date(2026, 11, 12)
    assert roc_to_date("2026-11-12") == date(2026, 11, 12)
    assert roc_to_date("20261112") == date(2026, 11, 12)
    assert roc_to_date("abc") is None


def test_numbers():
    assert to_number("1,056,842,457,091") == 1056842457091
    assert to_number("-1,165.28") == -1165.28
    assert to_number("--") is None
    assert to_number("<p>12.5</p>") == 12.5
    assert sign_from_html("<p style ='color:green'>-</p>") == -1
    assert sign_from_html("<p style= color:red>+</p>") == 1
    assert sign_from_html(" ") == 0


def test_fingerprint_ignores_punctuation_and_case():
    assert title_fingerprint("Fed Holds Rates!") == title_fingerprint("fed holds rates")


def test_grades_follow_decision_log_v1():
    assert direction(0.01) == "上漲" and direction(-0.01) == "下跌" and direction(0) == "平盤"
    assert abs_grade(0.04) == (1, "微漲")
    assert abs_grade(-0.65) == (2, "小跌")
    assert abs_grade(1.0) == (3, "明顯上漲")
    assert abs_grade(-2.63) == (4, "大跌")
    assert abs_grade(-4.51) == (5, "重挫")
    assert abs_grade(None) == (None, None)


def test_relative_grade():
    prev = [1.0, -1.0] * 10        # 標準差約 1.03
    assert z_score(2.0, prev[:19]) is None   # 不足 20 天
    z = z_score(2.0, prev)
    assert 1.9 < z < 2.0
    assert rel_label(z) == "偏大"
    assert rel_label(2.6) == "極端" and rel_label(0.3) == "正常" and rel_label(None) == "資料不足"


def test_gemini_falls_back_when_model_overloaded(monkeypatch):
    """最新模型回 503 時，要自動改用下一個模型，並回報實際使用的模型。"""
    import types as pytypes
    from pydantic import BaseModel
    from tracker.analysis import llm

    class Out(BaseModel):
        ok: bool

    calls = []

    class FakeModels:
        def list(self):
            return [pytypes.SimpleNamespace(name=f"models/{n}", supported_actions=["generateContent"])
                    for n in ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.8-flash-lite", "gemini-omni-flash-preview"]]

        def generate_content(self, model, contents, config=None):
            calls.append(model)
            if model == "gemini-3.8-flash":
                raise RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")
            return pytypes.SimpleNamespace(parsed=Out(ok=True), text='{"ok": true}')

    class FakeClient:
        def __init__(self, api_key, http_options=None):
            assert http_options is not None and http_options.timeout == llm.CALL_TIMEOUT_S * 1000  # 單次呼叫一定要有逾時
            self.models = FakeModels()

    import google.genai
    monkeypatch.setattr(google.genai, "Client", FakeClient)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    llm._model_cache.clear()
    obj, model = llm.generate_json("x", Out, "sys")
    assert obj.ok and model == "gemini-3.7-flash"
    assert calls == ["gemini-3.8-flash"] * 2 + ["gemini-3.7-flash"]
    assert llm.gemini_candidates(None)[:3] == ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.8-flash-lite"]


def test_industry_names_follow_twse_sectors():
    from tracker.config import INDUSTRIES, normalize_industry
    assert "半導體" in INDUSTRIES and INDUSTRIES["半導體"] == "IDX_SEMI"
    assert normalize_industry("晶圓代工") == "半導體"
    assert normalize_industry("金融保險業") == "金融保險"
    assert normalize_industry("航運類") == "航運"
    assert normalize_industry("太空旅遊") is None


def test_change_text_uses_points_for_rates():
    from tracker.utils import change_text
    assert change_text(5.10, 4.98, "%") == "+0.12 個百分點"
    assert change_text(110, 100, "點") == "+10.00%"
    assert change_text(1, None, "%") == "—"


def _fake_gemini(monkeypatch, behaviour):
    """建立假的 Gemini：behaviour(model) 回傳結果或丟出例外。"""
    import types as pytypes
    import google.genai
    from tracker.analysis import llm

    calls = []

    class FakeModels:
        def list(self):
            return [pytypes.SimpleNamespace(name=f"models/{n}", supported_actions=["generateContent"])
                    for n in ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.8-flash-lite"]]

        def generate_content(self, model, contents, config=None):
            calls.append(model)
            return behaviour(model)

    class FakeClient:
        def __init__(self, api_key, http_options=None):
            self.models = FakeModels()

    monkeypatch.setattr(google.genai, "Client", FakeClient)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    llm._model_cache.clear()
    return calls


def test_gemini_timeout_switches_model(monkeypatch):
    """單次呼叫逾時（2026-11-19 早班被取消的原因）要直接換下一個模型，不在同一個模型上重試。"""
    import types as pytypes
    from pydantic import BaseModel
    from tracker.analysis import llm

    class Out(BaseModel):
        ok: bool

    def behaviour(model):
        if model == "gemini-3.8-flash":
            raise RuntimeError("ReadTimeout: The read operation timed out")
        return pytypes.SimpleNamespace(parsed=Out(ok=True), text='{"ok": true}')

    calls = _fake_gemini(monkeypatch, behaviour)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    obj, model = llm.generate_json("x", Out, "sys")
    assert model == "gemini-3.7-flash" and calls == ["gemini-3.8-flash", "gemini-3.7-flash"]


def test_gemini_gives_up_after_budget(monkeypatch):
    """所有模型都忙碌時，超過時間上限就放棄（不能拖到 GitHub 把整個工作取消）。"""
    from pydantic import BaseModel
    from tracker.analysis import llm

    class Out(BaseModel):
        ok: bool

    clock = [0.0]
    monkeypatch.setattr(llm.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(llm.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))

    def behaviour(model):
        clock[0] += 100  # 每次呼叫花 100 秒後回 503
        raise RuntimeError("503 UNAVAILABLE")

    calls = _fake_gemini(monkeypatch, behaviour)
    with pytest.raises(llm.LLMError, match="時間上限|無法使用"):
        llm.generate_json("x", Out, "sys", budget_s=600)
    assert clock[0] <= 600 + 100 and len(calls) <= 6


def test_gdelt_stops_at_budget(monkeypatch):
    """GDELT 一直沒回應時，全部主題合計不超過時間上限。"""
    from tracker.collectors import news

    clock = [0.0]
    monkeypatch.setattr(news.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(news.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))

    def hang(*a, **k):
        clock[0] += 30
        raise TimeoutError("read timed out")

    monkeypatch.setattr(news, "http_get", hang)
    errors = []
    log = type("L", (), {"error": lambda self, where, msg: errors.append((where, msg))})()
    assert news.gdelt("1d", log, budget_s=200) == []
    assert clock[0] <= 200 + 30 and len(errors) == len(news.GDELT_QUERIES)


def test_rss_rows_keep_source_time_and_drop_undated(monkeypatch):
    """RSS：保留原始網址、媒體與發布時間；沒有時間或太舊的不收；Google News 標題去掉「 - 媒體」並記錄媒體名稱。"""
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    from tracker.collectors import news

    now = datetime.now(timezone.utc)
    fresh, old = format_datetime(now - timedelta(hours=2)), format_datetime(now - timedelta(days=3))
    xml = f"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
      <item><title>Chip stocks slide - Reuters</title><link>https://news.google.com/rss/articles/abc</link>
        <pubDate>{fresh}</pubDate><source url="https://www.reuters.com">Reuters</source></item>
      <item><title>Old story</title><link>https://x.example/old</link><pubDate>{old}</pubDate></item>
      <item><title>No date</title><link>https://x.example/nodate</link></item>
    </channel></rss>""".encode()
    rows = news._rss_rows(xml, "科技與半導體", "Google News RSS", None, None)
    assert len(rows) == 1
    r = rows[0]
    assert r["title"] == "Chip stocks slide" and r["source_name"] == "Reuters"
    assert r["url"] == "https://news.google.com/rss/articles/abc" and r["published_at"] is not None
    rows = news._rss_rows(xml, "綜合財經", "媒體 RSS", "cnbc.com", "United States")
    assert [x["source_name"] for x in rows] == ["cnbc.com"] and rows[0]["title"] == "Chip stocks slide - Reuters"


def test_late_written_prediction_is_not_ex_ante():
    """早班 08:59 開始、09:12 才寫入的判斷（12/18 實例）不算事前；網站讀取時更正舊紀錄。"""
    import sys
    import pandas as pd
    sys.path.insert(0, "app")
    import data as app_data
    p = pd.DataFrame({"target_trading_day": pd.to_datetime(["2026-12-18", "2026-12-17"]),
                      "created_at": pd.to_datetime(["2026-12-18T01:12:26Z", "2026-12-16T22:40:00Z"]).tz_convert("Asia/Taipei"),
                      "is_ex_ante": [True, True]})
    out = app_data.mark_late(p)
    assert out["is_ex_ante"].tolist() == [False, True] and out["written_late"].tolist() == [True, False]


def test_lucide_nav_icons():
    """導覽列每一頁都有 Lucide 線條圖示（不是 Emoji），線條 1.8、頁面網址不變。"""
    import re
    import sys
    sys.path.insert(0, "app")
    import icons
    app_src = open("app/streamlit_app.py", encoding="utf-8").read()
    paths = re.findall(r'url_path="([^"]+)"', app_src)
    assert paths == list(icons.NAV_ICONS)                         # 每一頁都有對應，順序相同
    assert not re.search(r"st\.Page\([^)]*icon=", app_src)        # 導覽列不再用 Emoji 圖示
    css = icons.nav_css()
    for p in paths:
        for kind in ("stTopNavLink", "stTopNavDropdownLink", "stSidebarNavLink"):   # 上方、收合清單、窄螢幕側邊欄
            assert f'a[data-testid="{kind}"][href$="/{p}"]::before' in css
    assert css.count("mask-image: url(") == 2 * len(paths)
    s = icons.svg("globe", 18)
    assert 'stroke-width="1.8"' in s and 'width="18"' in s and "<circle" in s
