# NSE Intraday Scanner (Free-data prototype)

A browser-based Streamlit dashboard for Windows and iPhone. It ranks a configurable NSE watchlist into bullish and bearish candidates using 5-minute Yahoo Finance candles.

## Important
This is an educational prototype. Yahoo Finance is not an official NSE real-time feed. Data can be delayed, incomplete, throttled, or unavailable. Use this for learning and paper trading only, not as a live execution signal. It does not place orders.

## Windows installation

1. Install Python 3.11 or newer from https://www.python.org/downloads/
   - During setup, enable **Add Python to PATH**.
2. Extract the ZIP file.
3. Open the extracted folder.
4. Click the address bar in File Explorer, type `cmd`, and press Enter.
5. Run:

```bat
py -m venv .venv
.venv\Scripts\activate
py -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

The dashboard should open in your browser at `http://localhost:8501`.

## Use on iPhone

### Same Wi-Fi network
1. Start Streamlit on your Windows PC with:
   `streamlit run app.py --server.address 0.0.0.0`
2. Find your PC's local IPv4 address by running `ipconfig` in Command Prompt.
3. On iPhone Safari, open:
   `http://YOUR-PC-IP:8501`
4. Keep the PC running and connected to the same Wi-Fi.

Windows Firewall may ask permission; allow access on your private network only.

### Away from home
You would need to deploy the app to a secure hosting service. Do not expose the development server directly to the public internet.

## Watchlist
The sidebar contains a starter list of large NSE stocks. You can edit it using Yahoo Finance ticker format, for example `RELIANCE.NS`. Constituents change over time; verify and maintain your own list.

## Scanner logic
- 5-minute candles
- EMA 9 and EMA 21
- RSI 14
- Session VWAP
- Relative volume against the preceding 20 bars
- First 15-minute range breakout/breakdown
- Rule-based strength score out of 100
- ATR-based reference stop and 1R/2R target levels

The score is a ranking heuristic, not a win probability. Backtest and paper-trade before considering any real-money use.
