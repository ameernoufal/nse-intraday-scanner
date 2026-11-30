import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf
from streamlit_autorefresh import st_autorefresh

IST = ZoneInfo("Asia/Kolkata")

st.set_page_config(page_title="NSE Intraday Scanner", page_icon="📈", layout="wide")

DEFAULT_SYMBOLS = [
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "TCS.NS",
    "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "LT.NS", "AXISBANK.NS",
    "KOTAKBANK.NS", "HINDUNILVR.NS", "BAJFINANCE.NS", "MARUTI.NS",
    "SUNPHARMA.NS", "TITAN.NS", "ULTRACEMCO.NS", "NTPC.NS",
    "POWERGRID.NS", "TATAMOTORS.NS", "TATASTEEL.NS", "ONGC.NS",
    "COALINDIA.NS", "WIPRO.NS", "HCLTECH.NS", "ADANIENT.NS",
    "ADANIPORTS.NS", "ASIANPAINT.NS", "BAJAJFINSV.NS", "GRASIM.NS",
    "JSWSTEEL.NS", "TECHM.NS", "INDUSINDBK.NS", "DRREDDY.NS",
    "CIPLA.NS", "EICHERMOT.NS", "HEROMOTOCO.NS", "DIVISLAB.NS",
    "APOLLOHOSP.NS", "BPCL.NS", "BRITANNIA.NS", "TATACONSUM.NS",
    "HINDALCO.NS", "M&M.NS", "SBILIFE.NS", "HDFCLIFE.NS",
    "BEL.NS", "TRENT.NS", "SHRIRAMFIN.NS", "ETERNAL.NS"
]

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def atr(df, period=14):
    prev_close = df["Close"].shift(1)
    tr = pd.concat([
        df["High"] - df["Low"],
        (df["High"] - prev_close).abs(),
        (df["Low"] - prev_close).abs()
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1/period, adjust=False).mean()

@st.cache_data(ttl=240, show_spinner=False)
def get_history(symbol):
    # Yahoo Finance is a convenient prototype source, not an exchange-grade feed.
    df = yf.Ticker(symbol).history(period="5d", interval="5m", auto_adjust=False)
    if df is None or df.empty:
        return pd.DataFrame()
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC").tz_convert("Asia/Kolkata")
    else:
        df.index = df.index.tz_convert("Asia/Kolkata")
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["Open", "High", "Low", "Close", "Volume"])
    return df

def analyse(symbol, df):
    if len(df) < 30:
        return None
    x = df.copy()
    x["EMA9"] = x["Close"].ewm(span=9, adjust=False).mean()
    x["EMA21"] = x["Close"].ewm(span=21, adjust=False).mean()
    x["RSI"] = rsi(x["Close"])
    x["ATR"] = atr(x)
    # Intraday VWAP reset for each trading date.
    typical = (x["High"] + x["Low"] + x["Close"]) / 3
    dates = pd.Index(x.index.date)
    x["PV"] = typical * x["Volume"]
    x["VWAP"] = x.groupby(dates)["PV"].cumsum() / x.groupby(dates)["Volume"].cumsum().replace(0, np.nan)

    last = x.iloc[-1]
    prior_vol = x["Volume"].iloc[-21:-1].mean()
    rel_vol = float(last["Volume"] / prior_vol) if prior_vol and prior_vol > 0 else 0.0
    close = float(last["Close"])
    rsi_value = float(last["RSI"]) if pd.notna(last["RSI"]) else 50.0
    vwap_value = float(last["VWAP"]) if pd.notna(last["VWAP"]) else close
    ema9, ema21 = float(last["EMA9"]), float(last["EMA21"])
    atr_value = float(last["ATR"]) if pd.notna(last["ATR"]) else close * 0.005

    # Today's first 15-minute range (3 x 5-minute bars).
    today = x[x.index.date == x.index[-1].date()]
    opening = today.iloc[:3] if len(today) >= 3 else today
    opening_high = float(opening["High"].max())
    opening_low = float(opening["Low"].min())
    breakout_up = close > opening_high
    breakout_down = close < opening_low

    bull = 0
    bear = 0
    bull += 25 if close > vwap_value else 0
    bear += 25 if close < vwap_value else 0
    bull += 20 if ema9 > ema21 else 0
    bear += 20 if ema9 < ema21 else 0
    bull += 20 if 55 <= rsi_value <= 75 else (10 if rsi_value > 50 else 0)
    bear += 20 if 25 <= rsi_value <= 45 else (10 if rsi_value < 50 else 0)
    bull += 20 if rel_vol >= 2 else (10 if rel_vol >= 1.5 else 0)
    bear += 20 if rel_vol >= 2 else (10 if rel_vol >= 1.5 else 0)
    bull += 15 if breakout_up else 0
    bear += 15 if breakout_down else 0

    direction = "WATCH"
    score = max(bull, bear)
    if bull >= 60 and bull > bear:
        direction = "BULLISH"
        score = bull
        stop = close - max(atr_value, close * 0.002)
        target1 = close + (close - stop)
        target2 = close + 2 * (close - stop)
    elif bear >= 60 and bear > bull:
        direction = "BEARISH"
        score = bear
        stop = close + max(atr_value, close * 0.002)
        target1 = close - (stop - close)
        target2 = close - 2 * (stop - close)
    else:
        stop = target1 = target2 = np.nan

    return {
        "Symbol": symbol.replace(".NS", ""),
        "Price": close,
        "Change %": (close / float(x["Close"].iloc[-2]) - 1) * 100,
        "Direction": direction,
        "Strength": int(score),
        "Rel. Volume": rel_vol,
        "RSI": rsi_value,
        "VWAP": vwap_value,
        "EMA 9": ema9,
        "EMA 21": ema21,
        "Entry ref.": close,
        "Stop-loss ref.": stop,
        "Target 1 ref.": target1,
        "Target 2 ref.": target2,
        "Updated": x.index[-1].strftime("%H:%M IST")
    }

st.title("📈 NSE Intraday Top-5 Scanner")
st.caption("Research dashboard • 5-minute candles • Manual trading only • Not investment advice")

with st.sidebar:
    st.header("Scanner settings")
    refresh = st.selectbox("Refresh interval", [5, 10, 15], index=0, format_func=lambda x: f"{x} minutes")
    st_autorefresh(interval=refresh * 60 * 1000, key="refresh")
    custom = st.text_area(
        "NSE symbols (one per line)",
        value="\n".join(DEFAULT_SYMBOLS),
        height=260,
        help="Use Yahoo Finance NSE ticker format, e.g. RELIANCE.NS"
    )
    symbols = list(dict.fromkeys(s.strip().upper() for s in custom.splitlines() if s.strip()))
    st.caption(f"{len(symbols)} symbols selected")
    run_scan = st.button("Run scan now", type="primary")

now = datetime.now(IST)
c1, c2, c3 = st.columns(3)
c1.metric("India time", now.strftime("%d %b %Y, %H:%M"))
c2.metric("Watchlist size", len(symbols))
c3.metric("Scan interval", f"{refresh} min")

if now.weekday() >= 5:
    st.info("Indian equity markets are normally closed on weekends. The scanner can still display the latest data returned by the data provider.")
elif not (now.hour > 9 or (now.hour == 9 and now.minute >= 15)) or now.hour >= 16:
    st.info("Outside normal NSE equity market hours (09:15–15:30 IST). Latest available provider data may be stale.")

if "scan_results" not in st.session_state:
    st.session_state.scan_results = None
if "last_scan_ts" not in st.session_state:
    st.session_state.last_scan_ts = 0.0

# The page reruns on the selected timer; scan again only when due, or on demand.
scan_due = (time.time() - st.session_state.last_scan_ts) >= refresh * 60
manual_refresh = st.button("Start / refresh scan")
if run_scan or manual_refresh:
    scan_due = True

if scan_due or st.session_state.scan_results is None:
    rows, failures = [], []
    progress = st.progress(0, text="Fetching market data…")
    for i, symbol in enumerate(symbols):
        try:
            hist = get_history(symbol)
            result = analyse(symbol, hist) if not hist.empty else None
            if result:
                rows.append(result)
            else:
                failures.append(symbol)
        except Exception:
            failures.append(symbol)
        progress.progress((i + 1) / max(len(symbols), 1), text=f"Scanning {symbol}…")
        time.sleep(0.03)
    progress.empty()
    st.session_state.scan_results = pd.DataFrame(rows)
    st.session_state.scan_failures = failures
    st.session_state.last_scan_ts = time.time()

data = st.session_state.scan_results
if data is not None and not data.empty:
    bullish = data[data["Direction"] == "BULLISH"].sort_values(["Strength", "Rel. Volume"], ascending=False).head(5)
    bearish = data[data["Direction"] == "BEARISH"].sort_values(["Strength", "Rel. Volume"], ascending=False).head(5)
    unusual = data[data["Rel. Volume"] >= 1.5].sort_values("Rel. Volume", ascending=False)

    st.subheader("Top 5 bullish candidates")
    st.dataframe(bullish, use_container_width=True, hide_index=True)
    st.subheader("Top 5 bearish candidates")
    st.dataframe(bearish, use_container_width=True, hide_index=True)
    st.subheader("Unusual-volume watchlist (1.5x+)")
    st.dataframe(unusual, use_container_width=True, hide_index=True)

    st.download_button(
        "Download full scan as CSV",
        data.to_csv(index=False).encode("utf-8"),
        file_name=f"nse_scan_{now.strftime('%Y%m%d_%H%M')}.csv",
        mime="text/csv"
    )
    st.caption(f"Symbols with usable data: {len(data)} / {len(symbols)}. Failed/unavailable: {', '.join(st.session_state.get('scan_failures', [])) or 'None'}")
else:
    st.warning("No usable data returned. Check your internet connection, symbol format, or try again later.")

st.divider()
st.markdown("""
**Important limitations**
- This starter version uses Yahoo Finance through `yfinance`; it is not an official NSE feed and is not guaranteed real-time, complete, or available.
- The free-data version is for learning and paper trading only. Do not use it as the sole basis for live orders.
- Strength is a rule-based ranking score, not a probability of profit.
- Entry, stop-loss and targets are reference calculations from recent candles, not personalized trade recommendations.
- Brokerage, taxes, slippage, circuit limits and liquidity can materially change outcomes.
""")
