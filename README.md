# 📊 樂活五線譜分析

以「樂活五線譜」（趨勢線 ± 標準差通道）分析股票、ETF、指數的價格位置，並提供 0050 / 00631L 換股操作建議的 Streamlit 網頁應用程式。

## 功能

- 輸入任意指數/ETF/股票代號，自動下載歷史價格並繪製五線譜（趨勢線、±1SD、±2SD）
- 股價採還原股價（`auto_adjust=True`），避免除息造成趨勢線失真
- 「指數/ETF/股票代號」輸入框支援模糊搜尋建議：
  - 全台股清單每日自動從證交所（上市）與櫃買中心（上櫃）公開資料 API 更新，涵蓋全台股與 ETF
  - 另外內建台灣、亞洲、美國重要指數與 ETF 固定清單（如 ^TWII 台灣加權指數、^GSPC S&P 500、^HSI 恆生指數、QQQ 等），與台股清單一併搜尋
  - 也可直接輸入清單以外的代號
- 內建「0050 操作策略建議（SOP）」表格，依目前價格所在五線譜區間（-2SD ~ +2SD）自動反白對應建議列
- 可調整回溯年限（1~10 年）

## 本機執行

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

瀏覽器開啟 http://localhost:8501

## 部署

本專案設計為部署在 [Streamlit Community Cloud](https://share.streamlit.io)：

1. 登入 share.streamlit.io（GitHub 帳號）
2. New app → 選擇本 repo，Branch `main`，Main file path `streamlit_app.py`
3. Deploy

## 技術棧

- [Streamlit](https://streamlit.io) — 網頁介面
- [yfinance](https://github.com/ranaroussi/yfinance) — 股價資料
- pandas / numpy — 資料處理與趨勢線計算
- matplotlib — 繪圖

## 免責聲明

本工具僅供技術分析參考，不構成投資建議，請自行評估風險並謹慎操作。
