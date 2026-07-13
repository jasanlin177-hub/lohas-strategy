"""
樂活五線譜分析 - Streamlit 部署版
部署平台：Streamlit Community Cloud (share.streamlit.io)
"""

import re

import requests
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta

# ================= 頁面設定 =================
st.set_page_config(page_title="樂活五線譜分析", page_icon="📊", layout="wide")

st.title("📊 樂活五線譜分析")
st.caption(f"資料來源：Yahoo Finance｜更新時間：{datetime.now().strftime('%Y-%m-%d %H:%M')}")

# 讓表格文字自動換行，避免欄位被截斷或需要橫向捲動
st.markdown(
    """
    <style>
    div[data-testid="stTable"] table { width: 100%; table-layout: fixed; }
    div[data-testid="stTable"] td, div[data-testid="stTable"] th {
        white-space: normal !important;
        word-break: break-word;
        vertical-align: top;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ================= 全台股清單（供輸入建議，每日自動更新一次） =================
# 若無法連線取得最新清單，退回這份精簡清單以維持基本可用性
FALLBACK_STOCK_SUGGESTIONS = {
    "0050.TW": "元大台灣50",
    "0056.TW": "元大高股息",
    "006208.TW": "富邦台50",
    "00631L.TW": "元大台灣50正2",
    "00675L.TW": "富邦台灣加權正2",
    "00637L.TW": "元大滬深300正2",
    "2330.TW": "台積電",
    "2317.TW": "鴻海",
    "2454.TW": "聯發科",
    "2412.TW": "中華電",
}

# 台灣、亞洲、美國重要指數與 ETF（固定清單，不隨每日股票清單更新而變動）
INDEX_SUGGESTIONS = {
    # 台灣
    "^TWII": "台灣加權指數",
    # 亞洲
    "^HSI": "恆生指數（香港）",
    "^N225": "日經225指數（日本）",
    "^KS11": "韓國綜合指數 KOSPI",
    "^STI": "新加坡海峽時報指數",
    "000001.SS": "上證指數（中國）",
    # 美國
    "^GSPC": "S&P 500 指數",
    "^DJI": "道瓊工業指數",
    "^IXIC": "那斯達克綜合指數",
    "^SOX": "費城半導體指數",
    "^RUT": "羅素2000指數",
    "SPY": "SPDR S&P500 ETF",
    "QQQ": "Invesco 那斯達克100 ETF",
    "VOO": "Vanguard S&P500 ETF",
    "DIA": "SPDR 道瓊工業 ETF",
}

STOCK_CODE_PATTERN = re.compile(r"^\d{4}$|^00\d{3,4}[A-Z]?$")


@st.cache_data(ttl=86400)
def load_full_stock_list():
    """從證交所（上市）與櫃買中心（上櫃）公開資料抓取全台股代號與名稱，每日快取一次。"""
    stock_map = {}

    try:
        resp = requests.get(
            "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", timeout=10
        )
        resp.raise_for_status()
        for item in resp.json():
            code = item.get("Code", "").strip()
            name = item.get("Name", "").strip()
            if code and name and STOCK_CODE_PATTERN.match(code):
                stock_map[f"{code}.TW"] = name
    except Exception:
        pass

    try:
        resp = requests.get(
            "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes", timeout=10
        )
        resp.raise_for_status()
        for item in resp.json():
            code = item.get("SecuritiesCompanyCode", "").strip()
            name = item.get("CompanyName", "").strip()
            if code and name and STOCK_CODE_PATTERN.match(code):
                stock_map[f"{code}.TWO"] = name
    except Exception:
        pass

    return stock_map or FALLBACK_STOCK_SUGGESTIONS


STOCK_SUGGESTIONS = {**load_full_stock_list(), **INDEX_SUGGESTIONS}
# 用字典精確對照「顯示字串 → 代號」，避免用空白切字串猜代號（公司名稱可能含空白，清單也可能不完整）
DISPLAY_TO_CODE = {f"{code} {name}": code for code, name in STOCK_SUGGESTIONS.items()}
STOCK_OPTIONS = sorted(DISPLAY_TO_CODE.keys(), key=lambda s: s.split(" ")[0])

# ================= 參數設定（主頁） =================
with st.container(border=True):
    st.subheader("⚙️ 參數設定")
    col_a, col_b, col_c, col_d = st.columns([2, 2, 2, 1])
    with col_a:
        default_display = next(
            (opt for opt, code in DISPLAY_TO_CODE.items() if code == "0050.TW"),
            STOCK_OPTIONS[0] if STOCK_OPTIONS else "0050.TW 元大台灣50",
        )
        default_index = STOCK_OPTIONS.index(default_display) if default_display in STOCK_OPTIONS else 0
        stock_choice = st.selectbox(
            "指數/ETF/股票代號",
            options=STOCK_OPTIONS,
            index=default_index,
            accept_new_options=True,
            filter_mode="fuzzy",
            help="輸入 1~2 個字即可從全台股、台美亞重要指數與 ETF 清單中篩選（股票清單每日自動更新），也可直接輸入其他代號（例如 2308.TW、^VIX）",
        )
        # 從清單中選的項目用字典精確對照代號；若是使用者自行輸入的自訂文字，則直接當作代號使用
        stock_symbol = DISPLAY_TO_CODE.get(stock_choice, stock_choice.strip()) if stock_choice else "0050.TW"
    with col_b:
        years_window = st.slider("回溯年限（年）", min_value=1.0, max_value=10.0, value=3.5, step=0.5)
    with col_c:
        show_strategy = st.checkbox("顯示「0050 操作策略建議（SOP）」", value=True)
    with col_d:
        st.write("")
        run_btn = st.button("🔄 重新計算", use_container_width=True)


# ================= 核心計算函式 =================
@st.cache_data(ttl=3600)
def calculate_lohas_strategy(symbol: str, years: float):
    end_date = datetime.now()
    start_date = end_date - timedelta(days=int(years * 365))

    df = yf.download(symbol, start=start_date, end=end_date, progress=False, auto_adjust=True)

    if df.empty:
        return None, None

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.reset_index()

    df["Date_Ordinal"] = pd.to_numeric(df.index)
    x = df["Date_Ordinal"].values
    y = df["Close"].values

    slope, intercept = np.polyfit(x, y, 1)
    df["TL"] = slope * x + intercept

    residuals = y - df["TL"].values
    std_dev = float(np.std(residuals))

    latest = df.iloc[-1]
    price = float(latest["Close"])
    tl = float(latest["TL"])

    tl_plus_2sd = tl + 2 * std_dev
    tl_plus_1sd = tl + 1 * std_dev
    tl_minus_1sd = tl - 1 * std_dev
    tl_minus_2sd = tl - 2 * std_dev

    result = {"price": price, "tl": tl, "sd": std_dev}

    if price < tl_minus_2sd:
        result["pos"] = "📉 跌破 -2SD (極度悲觀)"
        result["zone"] = "m2sd"
    elif price < tl_minus_1sd:
        result["pos"] = "📉 跌破 -1SD (相對悲觀)"
        result["zone"] = "m1sd"
    elif price > tl_plus_2sd:
        result["pos"] = "📈 漲至 +2SD (極度樂觀)"
        result["zone"] = "p2sd"
    elif price > tl_plus_1sd:
        result["pos"] = "📈 漲至 +1SD (相對樂觀)"
        result["zone"] = "p1sd"
    else:
        result["pos"] = "⚖️ 回歸趨勢線 (價值回歸)"
        result["zone"] = "tl"

    return df, result


# ================= 執行計算 =================
if run_btn:
    calculate_lohas_strategy.clear()

with st.spinner("下載資料並計算中..."):
    df, advice = calculate_lohas_strategy(stock_symbol, years_window)

if df is None:
    st.error(f"查無「{stock_symbol}」的資料，請確認指數/ETF/股票代號是否正確。")
    st.stop()

val_price = advice["price"]
val_tl = advice["tl"]
val_sd = advice["sd"]
val_p2sd = val_tl + 2 * val_sd
val_p1sd = val_tl + 1 * val_sd
val_m1sd = val_tl - 1 * val_sd
val_m2sd = val_tl - 2 * val_sd

# ================= 文字報告 =================
col1, col2, col3 = st.columns(3)
col1.metric("現價", f"{val_price:.2f}")
col2.metric("趨勢線 (TL)", f"{val_tl:.2f}")
col3.metric("標準差 (SD)", f"{val_sd:.2f}")

st.subheader(f"目前位置：{advice['pos']}")

# ================= 繪圖 =================
fig, ax = plt.subplots(figsize=(12, 7))

line_price, = ax.plot(df["Date"], df["Close"], color="black", alpha=0.75, linewidth=2)
line_tl, = ax.plot(df["Date"], df["TL"], color="green", linestyle="--", linewidth=2)

line_p2sd, = ax.plot(df["Date"], df["TL"] + 2 * val_sd, color="red", linewidth=1)
line_p1sd, = ax.plot(df["Date"], df["TL"] + 1 * val_sd, color="orange", linewidth=1)
line_m1sd, = ax.plot(df["Date"], df["TL"] - 1 * val_sd, color="cyan", linewidth=1)
line_m2sd, = ax.plot(df["Date"], df["TL"] - 2 * val_sd, color="blue", linewidth=1)

ax.fill_between(df["Date"], df["TL"] + 1 * val_sd, df["TL"] + 2 * val_sd, color="red", alpha=0.05)
ax.fill_between(df["Date"], df["TL"] - 2 * val_sd, df["TL"] - 1 * val_sd, color="blue", alpha=0.05)

legend_handles = [line_price, line_p2sd, line_p1sd, line_tl, line_m1sd, line_m2sd]
legend_labels = [
    f"Price: {val_price:.2f}",
    f"+2SD: {val_p2sd:.2f}",
    f"+1SD: {val_p1sd:.2f}",
    f"TL (Trend): {val_tl:.2f}",
    f"-1SD: {val_m1sd:.2f}",
    f"-2SD: {val_m2sd:.2f}",
]
ax.legend(legend_handles, legend_labels, loc="upper left", frameon=True, fontsize=10)

ax.set_title(f"{stock_symbol} Lohas Strategy ({years_window}Y Window)", fontsize=14)
ax.grid(True, alpha=0.3)
fig.tight_layout()

st.pyplot(fig)

# ================= 操作策略建議 (SOP) =================
if show_strategy:
    st.divider()
    st.subheader("💡 0050 操作策略建議（SOP）")
    st.caption("此建議僅供參考，非投資建議，請自行評估風險並謹慎操作。")

    strategy_rows = [
        {
            "zone": "p2sd",
            "五線譜位置": "漲至 +2SD",
            "市場情緒": "極度樂觀",
            "訊號含義": "風險警示：機率上的超漲區，隨時可能回調。",
            "操作動作 (SOP)": "【防守/現金】續抱 0050 或考慮減碼轉現金",
            "目標持股配置": "陸續出脫至 100% (0050)",
            "策略邏輯": "此時嚴禁持有槓桿ETF。若保守者甚至可減碼 0050，保留現金等待下一次循環。",
        },
        {
            "zone": "p1sd",
            "五線譜位置": "漲至 +1SD",
            "市場情緒": "相對樂觀",
            "訊號含義": "獲利了結(二)：股價高於平均，追高風險增加。",
            "操作動作 (SOP)": "【逐步退場】將手上 15% 的 00631L 賣出轉回 0050",
            "目標持股配置": "75% (0050) / 25% (00631L)",
            "策略邏輯": "魚尾留給別人吃。此階段正2雖漲得快，但若回檔也跌得深，回歸原型ETF以保住戰果。",
        },
        {
            "zone": "tl",
            "五線譜位置": "回升至 TL(趨勢線)",
            "市場情緒": "價值回歸",
            "訊號含義": "獲利了結(一)：股價回到合理區間，魚身已吃到一段。",
            "操作動作 (SOP)": "【逐步退場】將手上 30% 的 00631L 賣出轉回 0050",
            "目標持股配置": "60% (0050) / 40% (00631L)",
            "策略邏輯": "鎖住低檔加碼的獲利，避免因市場在均線附近震盪造成槓桿耗損（Volatility Drag）。",
        },
        {
            "zone": "m1sd",
            "五線譜位置": "跌破 −1SD",
            "市場情緒": "相對悲觀",
            "訊號含義": "初步買點：股價低於平均，下跌風險降低。",
            "操作動作 (SOP)": "【換檔攻擊】將 30% 的 0050 賣出轉入 00631L",
            "目標持股配置": "70% (0050) / 30% (00631L)",
            "策略邏輯": "在相對低點適度增加曝險，若市場直接V轉可吃到超額報酬；若續跌則保留大部分防守力。",
        },
        {
            "zone": "m2sd",
            "五線譜位置": "跌破 −2SD",
            "市場情緒": "極度悲觀",
            "訊號含義": "黃金買點：機率上的超跌區，反彈勝率極高。",
            "操作動作 (SOP)": "【加強攻擊】再將 40% 的 0050 賣出轉入 00631L",
            "目標持股配置": "30% (0050) / 70% (00631L)",
            "策略邏輯": "在勝率最高時將槓桿開到最大（此策略上限），利用正2在反彈段的複利效應最大化獲利。",
        },
    ]

    strategy_df = pd.DataFrame(strategy_rows).drop(columns=["zone"])
    current_zone = advice["zone"]

    def highlight_current(row):
        row_zone = strategy_rows[row.name]["zone"]
        if row_zone == current_zone:
            return ["background-color: #ffe680"] * len(row)
        return [""] * len(row)

    st.table(strategy_df.style.apply(highlight_current, axis=1).hide(axis="index"))

    zone_index = [r["zone"] for r in strategy_rows].index(current_zone)
    current_action = strategy_df.iloc[zone_index]["操作動作 (SOP)"]
    notice_fn = st.warning if current_zone in ("p1sd", "p2sd") else st.info
    notice_fn(f"👉 目前位置對應建議：{current_action}")
