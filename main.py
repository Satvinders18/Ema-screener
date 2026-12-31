import yfinance as yf, pandas as pd, requests, os, json, datetime
import warnings
from zoneinfo import ZoneInfo
warnings.filterwarnings('ignore')

now = datetime.datetime.now(ZoneInfo("Asia/Kolkata"))
if now.weekday() >= 5 or not (datetime.time(14,30) <= now.time() <= datetime.time(15,10)):
    print("Time sahi nahi hai, scan skip:", now)
    exit()

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg})

sent_file = "sent_alerts.json"
today = str(now.date())
try:
    state = json.load(open(sent_file))
except:
    state = {}
if state.get("date") != today:
    state = {"date": today, "stocks": []}
sent = set(state["stocks"])

print("Loading Nifty 500 List...")
url_nse = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
symbols = [s + ".NS" for s in pd.read_csv(url_nse, storage_options={"User-Agent":"Mozilla/5.0"})['Symbol'].tolist()]
print(f"Total Stocks: {len(symbols)}")

def psar_below(df):
    high, low, close = df['High'], df['Low'], df['Close']
    psar, ep, af, up = float(low.iloc[-20]), float(high.iloc[-20]), 0.02, True
    for i in range(-19, 0):
        if up:
            psar = psar + af * (ep - psar)
            if high.iloc[i] > ep:
                ep, af = float(high.iloc[i]), min(af + 0.02, 0.2)
            if low.iloc[i] < psar:
                up, psar, ep, af = False, ep, float(low.iloc[i]), 0.02
        else:
            psar = psar + af * (ep - psar)
            if low.iloc[i] < ep:
                ep, af = float(low.iloc[i]), min(af + 0.02, 0.2)
            if high.iloc[i] > psar:
                up, psar, ep, af = True, ep, float(high.iloc[i]), 0.02
    return up and psar < float(close.iloc[-1])

print("Downloading data...")
data = yf.download(symbols, period="6mo", interval="1d", group_by="ticker", progress=False, auto_adjust=True, threads=True)

for symbol in symbols:
    try:
        if symbol in sent:
            continue
        df = data[symbol].dropna().copy()
        if len(df) < 30:
            continue
        df['EMA5'] = df['Close'].ewm(span=5, adjust=False).mean()
        df['EMA10'] = df['Close'].ewm(span=10, adjust=False).mean()
        df['EMA20'] = df['Close'].ewm(span=20, adjust=False).mean()
        last, prev = df.iloc[-1], df.iloc[-2]
        price = float(last['Close'])
        emas = [float(prev['EMA5']), float(prev['EMA10']), float(prev['EMA20'])]
        spread = (max(emas) - min(emas)) / price
        crossover = float(last['EMA5']) > float(last['EMA10']) > float(last['EMA20'])
        was_not = float(prev['EMA5']) <= float(prev['EMA10'])
        old = df.iloc[-4]
        emas_now = [float(last['EMA5']), float(last['EMA10']), float(last['EMA20'])]
        emas_old = [float(old['EMA5']), float(old['EMA10']), float(old['EMA20'])]
        spread_now = (max(emas_now) - min(emas_now)) / price
        spread_old = (max(emas_old) - min(emas_old)) / float(old['Close'])
        if spread_now < 0.0025 and spread_now < spread_old and float(last['EMA5']) < float(last['EMA20']) and symbol + "-PRE" not in sent:
            send_telegram(f"🔶 PRE-CROSSOVER WATCH: {symbol}\nPrice: {price:.2f}\nEMA Gap: {spread_now*100:.2f}%\nCross 1-2 din me ho sakta hai")
            sent.add(symbol + "-PRE")
            print("Pre-Alert:", symbol)
        if spread < 0.006 and crossover and was_not and psar_below(df):
            send_telegram(f"🚀 EMA Crossover Alert\nStock: {symbol}\nPrice: {price:.2f}\n5/10/20 EMA ek point pe cross hue\nPSAR Bullish - Daily TF")
            sent.add(symbol)
            print("Alert:", symbol)
    except Exception as e:
        print(symbol, e)
        continue

json.dump({"date": today, "stocks": list(sent)}, open(sent_file, "w"))
print("Scan Done")
