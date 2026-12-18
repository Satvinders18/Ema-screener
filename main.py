import yfinance as yf, pandas as pd, requests, os, json
import warnings
warnings.filterwarnings('ignore')
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=10)
sent_file = "sent_alerts.json"
sent = set(json.load(open(sent_file))) if os.path.exists(sent_file) else set()
print("Loading Nifty 500 List...")
url_nse = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
symbols = [s + ".NS" for s in pd.read_csv(url_nse)['Symbol'].tolist()]
print(f"Total Stocks: {len(symbols)}")
daily_data = yf.download(symbols, period="6mo", interval="1d", progress=False, auto_adjust=True, group_by='ticker', threads=True)
intraday_data = yf.download(symbols, period="5d", interval="15m", progress=False, auto_adjust=True, group_by='ticker', threads=True)
results = []
for sym in symbols:
    try:
        try: d_close = daily_data[sym]['Close'].dropna()
        except: continue
        if len(d_close) < 30: continue
        d_e5 = d_close.ewm(span=5, adjust=False).mean().iloc[-1]
        d_e10 = d_close.ewm(span=10, adjust=False).mean().iloc[-1]
        d_e20 = d_close.ewm(span=20, adjust=False).mean().iloc[-1]
        if not (d_e5 > d_e10 > d_e20): continue
        try: i_df = intraday_data[sym].dropna()
        except: continue
        if len(i_df) < 30: continue
        close = i_df['Close']
        vol = float(i_df['Volume'].iloc[-1])
        price = float(close.iloc[-1])
        if price < 100 or vol < 10000: continue
        e5 = close.ewm(span=5, adjust=False).mean()
        e10 = close.ewm(span=10, adjust=False).mean()
        e20 = close.ewm(span=20, adjust=False).mean()
        fresh = (e5.iloc[-2] < e10.iloc[-2]) and (e5.iloc[-1] > e10.iloc[-1]) and (e10.iloc[-1] > e20.iloc[-1])
        if not fresh: continue
        key = f"{sym}_{str(i_df.index[-1])}"
        if key in sent: continue
        sent.add(key)
        results.append({"Stock": sym.replace(".NS",""), "Price": round(price,2), "EMA5": round(float(e5.iloc[-1]),2), "EMA10": round(float(e10.iloc[-1]),2), "EMA20": round(float(e20.iloc[-1]),2), "Time": str(i_df.index[-1])})
    except: continue
df_out = pd.DataFrame(results)
if not df_out.empty:
    msg = f"🔥 *ALL STOCKS | STRONG SIGNAL* 🔥\nDaily Bullish ✅ + 15m Fresh Cross\nTotal: {len(df_out)}\n"
    for _, row in df_out.iterrows():
        msg += f"\n✅ *{row['Stock']}* - Rs.{row['Price']} | EMA {row['EMA5']} > {row['EMA10']} > {row['EMA20']}"
    msg += f"\n\nTime: {df_out.iloc[0]['Time']}\nDhan me Volume check karke hi lena."
    send_telegram(msg)
    print(msg)
    json.dump(list(sent), open(sent_file, "w"))
else:
    print("All 500 me koi Strong Signal nahi")
