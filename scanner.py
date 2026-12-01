import io
import requests
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timezone, timedelta

FIREBASE_URL = "https://mj-stock-15f1b-default-rtdb.asia-southeast1.firebasedatabase.app/mj_eod_scanners.json"

FALLBACK_FNO_SYMBOLS = [
    "360ONE", "ABB", "ABCAPITAL", "ABFRL", "ACC", "ADANIENSOL", "ADANIENT", "ADANIGREEN",
    "ADANIPORTS", "ALKEM", "AMBER", "AMBUJACEM", "ANGELONE", "APLAPOLLO", "APOLLOHOSP",
    "APOLLOTYRE", "ASHOKLEY", "ASIANPAINT", "ASTRAL", "ATGL", "AUBANK", "AUROPHARMA",
    "AXISBANK", "BAJAJ-AUTO", "BAJAJFINSV", "BAJFINANCE", "BALKRISIND", "BANDHANBNK",
    "BANKBARODA", "BANKINDIA", "BDL", "BEL", "BHARATFORG", "BHARTIARTL", "BHEL",
    "BIOCON", "BLUESTARCO", "BOSCHLTD", "BPCL", "BRITANNIA", "BSE", "CAMS",
    "CANBK", "CANFINHOME", "CDSL", "CESC", "CGPOWER", "CHAMBLFERT", "CHOLAFIN",
    "CIPLA", "COALINDIA", "COFORGE", "COLPAL", "CONCOR", "CROMPTON", "CUMMINSIND",
    "CYIENT", "DABUR", "DALBHARAT", "DEEPAKNTR", "DELHIVERY", "DIVISLAB", "DIXON",
    "DLF", "DMART", "DRREDDY", "EICHERMOT", "ESCORTS", "ETERNAL", "EXIDEIND",
    "FEDERALBNK", "FORTIS", "GAIL", "GLENMARK", "GMRAIRPORT", "GODREJCP", "GODREJPROP",
    "GRANULES", "GRASIM", "HAL", "HAVELLS", "HCLTECH", "HDFCAMC", "HDFCBANK",
    "HDFCLIFE", "HEROMOTOCO", "HINDALCO", "HINDCOPPER", "HINDPETRO", "HINDUNILVR", "HUDCO",
    "ICICIBANK", "ICICIGI", "ICICIPRULI", "IDEA", "IDFCFIRSTB", "IEX", "IGL",
    "INDHOTEL", "INDIAMART", "INDIANB", "INDIGO", "INDUSINDBK", "INDUSTOWER", "INFY",
    "INOXWIND", "IOC", "IPCALAB", "IRCTC", "IREDA", "IRFC", "ITC",
    "JINDALSTEL", "JIOFIN", "JKCEMENT", "JSL", "JSWENERGY", "JSWSTEEL", "JUBLFOOD",
    "KALYANKJIL", "KAYNES", "KEI", "KFINTECH", "KOTAKBANK", "KPITTECH", "LAURUSLABS",
    "LICHSGFIN", "LICI", "LODHA", "LT", "LTF", "LTIM", "LTTS",
    "LUPIN", "M&M", "M&MFIN", "MANAPPURAM", "MANKIND", "MARICO", "MARUTI",
    "MAXHEALTH", "MAZDOCK", "MCX", "METROPOLIS", "MFSL", "MGL", "MOTHERSON",
    "MPHASIS", "MRF", "MUTHOOTFIN", "NATIONALUM", "NAUKRI", "NBCC", "NCC",
    "NESTLEIND", "NHPC", "NMDC", "NTPC", "NYKAA", "OBEROIRLTY", "OFSS",
    "OIL", "ONGC", "PAGEIND", "PATANJALI", "PAYTM", "PERSISTENT", "PETRONET",
    "PFC", "PGEL", "PHOENIXLTD", "PIDILITIND", "PIIND", "PNB", "PNBHOUSING",
    "POLICYBZR", "POLYCAB", "POONAWALLA", "POWERGRID", "POWERINDIA", "PRESTIGE", "RBLBANK",
    "RECLTD", "RELIANCE", "RVNL", "SAIL", "SBICARD", "SBILIFE", "SBIN",
    "SHREECEM", "SHRIRAMFIN", "SIEMENS", "SJVN", "SOLARINDS", "SONACOMS", "SRF",
    "SUNPHARMA", "SUPREMEIND", "SYNGENE", "TATACHEM", "TATACOMM", "TATACONSUM", "TATAELXSI",
    "TATAMOTORS", "TATAPOWER", "TATASTEEL", "TATATECH", "TCS", "TECHM", "TIINDIA",
    "TITAGARH", "TITAN", "TORNTPHARM", "TORNTPOWER", "TRENT", "TVSMOTOR", "ULTRACEMCO",
    "UNIONBANK", "UNITDSPR", "UNOMINDA", "UPL", "VBL", "VEDL", "VOLTAS",
    "WAAREEENER", "WIPRO", "YESBANK", "ZYDUSLIFE"
]

def fetch_all_nse_symbols():
    fno_set = set()
    all_eq_set = set()

    # 1. NSE F&O लिस्ट
    try:
        s = requests.Session()
        s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://www.nseindia.com/"
        })
        s.get("https://www.nseindia.com", timeout=8)
        r = s.get("https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O", timeout=10)
        if r.status_code == 200:
            for row in r.json().get("data", []):
                sym = row.get("symbol", "").strip()
                if sym and "NIFTY" not in sym:
                    fno_set.add(sym)
    except Exception:
        pass

    if len(fno_set) < 100:
        fno_set = set(FALLBACK_FNO_SYMBOLS)

    # 2. सभी NSE Cash (EQ) स्टॉक्स - मल्टीपल सोर्स से ताकि कभी ब्लॉक न हो
    csv_urls = [
        "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
        "https://raw.githubusercontent.com/maanavshah/stock-market-india/master/nse_stocks.csv",
        "https://raw.githubusercontent.com/datasets/nse-india/main/data/equity.csv"
    ]
    for url in csv_urls:
        if len(all_eq_set) > 1500:
            break
        try:
            res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            if res.status_code == 200 and "SYMBOL" in res.text.upper():
                df_csv = pd.read_csv(io.StringIO(res.text))
                df_csv.columns = [c.strip().upper() for c in df_csv.columns]
                if "SERIES" in df_csv.columns:
                    df_csv = df_csv[df_csv["SERIES"].astype(str).str.strip() == "EQ"]
                sym_col = "SYMBOL" if "SYMBOL" in df_csv.columns else df_csv.columns[0]
                for sym in df_csv[sym_col].dropna():
                    s_clean = str(sym).strip()
                    if s_clean and len(s_clean) <= 20:
                        all_eq_set.add(s_clean)
        except Exception:
            continue

    # 3. TradingView Scanner API (बिना volume filter के सभी NSE stocks)
    try:
        tv_url = "https://scanner.tradingview.com/india/scan"
        payload = {
            "filter": [
                {"left": "exchange", "operation": "equal", "right": "NSE"},
                {"left": "close", "operation": "greater", "right": 45}
            ],
            "columns": ["name"],
            "range": [0, 3000]
        }
        res_tv = requests.post(tv_url, json=payload, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        if res_tv.status_code == 200:
            for item in res_tv.json().get("data", []):
                full_sym = item.get("s", "")
                if full_sym.startswith("NSE:"):
                    sym = full_sym.replace("NSE:", "").replace("_", "&").strip()
                    if sym and not any(sym.endswith(x) for x in ["-BE", "-BZ", "-SM", "-ST", "-IT"]):
                        all_eq_set.add(sym)
    except Exception as e:
        print("TV fetch warning:", e)

    all_eq_set.update(fno_set)
    print(f"F&O Count: {len(fno_set)} | Total NSE Symbols Loaded: {len(all_eq_set)}")
    print("Check CGCL/SATIN/CEIGALL in list:", {s: (s in all_eq_set) for s in ["CGCL", "SATIN", "CEIGALL", "AFCONS"]})
    return sorted(list(fno_set)), sorted(list(all_eq_set))

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def calc_atr(df, period=14):
    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift()).abs()
    lc = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr.rolling(period).mean()

def main():
    ist = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist)
    print(f"Running MJ EOD Scanner at {now_ist.strftime('%d-%b-%Y %I:%M %p IST')}")

    fno_symbols, all_symbols = fetch_all_nse_symbols()
    fno_set = set(fno_symbols)

    all_tickers = [f"{s}.NS" for s in all_symbols]
    fno_tickers = [f"{s}.NS" for s in fno_symbols]

    # auto_adjust=False: Chartink की तरह Raw Unadjusted NSE Prices का उपयोग करें
    daily_frames = {}
    batch_size = 250
    for i in range(0, len(all_tickers), batch_size):
        batch = all_tickers[i:i + batch_size]
        raw = yf.download(batch, period="1y", interval="1d", group_by="ticker", auto_adjust=False, threads=True, progress=False)
        for tkr in batch:
            try:
                sub = raw[tkr].dropna(subset=["Close", "High", "Low", "Volume"]).copy()
                if len(sub) >= 22:
                    daily_frames[tkr] = sub
            except Exception:
                continue

    intra_raw = yf.download(fno_tickers, period="15d", interval="60m", group_by="ticker", auto_adjust=False, threads=True, progress=False)

    results = {
        "updated_at": now_ist.strftime("%d-%b-%Y %I:%M %p IST"),
        "market_date": "",
        "s1_200ema_squeeze_up": [],
        "s2_200ema_breakdown": [],
        "s3_next_day_squeeze": [],
        "s4_consolidation_7d": [],
        "s5_7days_range_bound": [],
        "s6_two_hour_close": [],
        "s7_bb_breakout_buy": [],
        "s8_bb_breakdown_sell": []
    }

    latest_candle_date = None

    for sym in all_symbols:
        tkr = f"{sym}.NS"
        df = daily_frames.get(tkr)
        if df is None or len(df) < 22:
            continue

        is_fno = sym in fno_set

        last_date_str = df.index[-1].strftime("%d-%b-%Y")
        if is_fno and latest_candle_date is None:
            latest_candle_date = last_date_str

        # Bollinger Bands (20, 2) - Chartink Exact Formula
        bb_mid = df["Close"].rolling(20).mean()
        bb_std = df["Close"].rolling(20).std(ddof=0)
        df["bb_upper"] = bb_mid + (2 * bb_std)
        df["bb_lower"] = bb_mid - (2 * bb_std)
        df["bbw_pct"] = ((df["bb_upper"] - df["bb_lower"]) / bb_mid) * 100

        last = df.iloc[-1]
        prev = df.iloc[-2]
        pct = round(((last["Close"] - prev["Close"]) / prev["Close"]) * 100, 2)

        item = {
            "symbol": sym,
            "seg": "F&O" if is_fno else "CASH",
            "close": round(float(last["Close"]), 2),
            "pct": pct,
            "pdh": round(float(last["High"]), 2),
            "pdl": round(float(last["Low"]), 2),
            "vol": int(last["Volume"])
        }

        # 7. SWING BB BREAKOUT - BUY
        if (
            pd.notna(last["bbw_pct"]) and
            last["bbw_pct"] < 15.0 and
            last["Volume"] > 100000 and
            last["Close"] > 50 and
            last["Close"] > last["bb_upper"]
        ):
            results["s7_bb_breakout_buy"].append(item)

        # 8. SWING BB BREAKDOWN - SELL
        if (
            pd.notna(last["bbw_pct"]) and
            last["bbw_pct"] < 15.0 and
            last["Volume"] > 100000 and
            last["Close"] > 50 and
            last["Close"] < last["bb_lower"]
        ):
            results["s8_bb_breakdown_sell"].append(item)

        # पुराने स्कैनर 1 से 6: सिर्फ़ लेटेस्ट F&O स्टॉक्स पर
        if not is_fno or len(df) < 205:
            continue

        df["ema20"] = df["Close"].ewm(span=20, adjust=False).mean()
        df["ema50"] = df["Close"].ewm(span=50, adjust=False).mean()
        df["ema200"] = df["Close"].ewm(span=200, adjust=False).mean()
        df["rsi14"] = calc_rsi(df["Close"], 14)
        df["atr14"] = calc_atr(df, 14)
        df["atr14_sma10"] = df["atr14"].rolling(10).mean()
        df["range"] = df["High"] - df["Low"]
        df["range_sma7"] = df["range"].rolling(7).mean()
        df["bbw_sma10"] = df["bbw_pct"].rolling(10).mean()

        last = df.iloc[-1]
        max5_h = df["High"].tail(5).max()
        min5_l = df["Low"].tail(5).min()
        range5_pct = (max5_h - min5_l) / last["Close"]

        if (
            last["Close"] > last["ema200"] and
            last["Close"] <= last["ema200"] * 1.03 and
            last["ema20"] > last["ema50"] and
            range5_pct <= 0.045 and
            last["rsi14"] >= 50 and
            last["atr14"] < df["atr14_sma10"].iloc[-2] and
            last["Close"] > last["ema20"]
        ):
            results["s1_200ema_squeeze_up"].append(item)

        if (
            last["Close"] < last["ema200"] and
            last["Close"] >= last["ema200"] * 0.95 and
            last["ema20"] < last["ema50"] and
            range5_pct <= 0.060 and
            last["rsi14"] <= 50 and
            last["atr14"] < df["atr14_sma10"].iloc[-2] and
            last["Close"] < last["ema20"]
        ):
            results["s2_200ema_breakdown"].append(item)

        if (
            last["range"] < (last["range_sma7"] * 0.70) and
            last["bbw_pct"] < last["bbw_sma10"]
        ):
            results["s3_next_day_squeeze"].append(item)

        max7_h = df["High"].tail(7).max()
        min7_l = df["Low"].tail(7).min()
        if max7_h <= (min7_l * 1.04):
            results["s4_consolidation_7d"].append(item)

        if len(df) >= 9 and last["Close"] > 50:
            c0 = df["Close"].iloc[-1]
            c1 = df["Close"].iloc[-2]
            in_bounds = (
                c0 < df["High"].iloc[-2] and c0 > df["Low"].iloc[-2] and
                all(c1 < df["High"].iloc[-k] and c1 > df["Low"].iloc[-k] for k in range(3, 9))
            )
            if in_bounds:
                results["s5_7days_range_bound"].append(item)

        try:
            idf = intra_raw[tkr].dropna(subset=["High", "Low", "Close"]).copy()
            if len(idf) >= 35:
                if idf.index.tz is None:
                    idf.index = idf.index.tz_localize("UTC").tz_convert(ist)
                else:
                    idf.index = idf.index.tz_convert(ist)

                idf["date"] = idf.index.date
                idf["hour"] = idf.index.hour
                idf["slot"] = np.where(idf["hour"] < 11, 1, np.where(idf["hour"] < 13, 2, 3))

                df_2h = idf.groupby(["date", "slot"], as_index=False).agg({
                    "High": "max",
                    "Low": "min",
                    "Close": "last"
                }).sort_values(["date", "slot"]).reset_index(drop=True)

                if len(df_2h) >= 16:
                    df_2h["atr14"] = calc_atr(df_2h, 14)
                    last_2h = df_2h.iloc[-1]
                    if last_2h["slot"] == 3 and (last_2h["High"] - last_2h["Low"]) < (last_2h["atr14"] * 0.40):
                        results["s6_two_hour_close"].append(item)
        except Exception:
            pass

    results["s7_bb_breakout_buy"].sort(key=lambda x: (0 if x["seg"] == "F&O" else 1, -x["pct"]))
    results["s8_bb_breakdown_sell"].sort(key=lambda x: (0 if x["seg"] == "F&O" else 1, x["pct"]))

    results["market_date"] = latest_candle_date or ""
    res = requests.put(FIREBASE_URL, json=results)
    print("Firebase status:", res.status_code, "| Date:", results["market_date"])
    print("Counts:", {k: len(v) for k, v in results.items() if isinstance(v, list)})

if __name__ == "__main__":
    main()
    
