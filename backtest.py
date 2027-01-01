import yfinance as yf
import pandas as pd

df = yf.download("^NSEI", period="60d", interval="5m", progress=False)
if isinstance(df.columns, pd.MultiIndex):
    df.columns = df.columns.get_level_values(0)
df = df.tz_convert("Asia/Kolkata")
df["date"] = df.index.date
df["time"] = df.index.strftime("%H:%M")

trades = []

for day, d in df.groupby("date"):
    opening = d[(d["time"] >= "09:15") & (d["time"] < "09:30")]
    rest = d[(d["time"] >= "09:30") & (d["time"] <= "15:25")]
    if len(opening) < 3 or rest.empty:
        continue

    hi = opening["High"].max()
    lo = opening["Low"].min()

    for i in range(len(rest)):
        c = rest.iloc[i]

        # Low todkar wapas andar close = BUY
        if c["Low"] < lo and c["Close"] > lo:
            entry, sl, target, side = c["Close"], c["Low"], hi, "BUY"
        # High todkar wapas andar close = SELL
        elif c["High"] > hi and c["Close"] < hi:
            entry, sl, target, side = c["Close"], c["High"], lo, "SELL"
        else:
            continue

        risk = abs(entry - sl)
        if risk < 5:   # bahut chhota stop loss, noise hai
            break

        result, exit_price = "OPEN", rest.iloc[-1]["Close"]
        for j in range(i + 1, len(rest)):
            n = rest.iloc[j]
            if side == "BUY":
                if n["Low"] <= sl:
                    result, exit_price = "SL", sl
                    break
                if n["High"] >= target:
                    result, exit_price = "TARGET", target
                    break
            else:
                if n["High"] >= sl:
                    result, exit_price = "SL", sl
                    break
                if n["Low"] <= target:
                    result, exit_price = "TARGET", target
                    break

        points = (exit_price - entry) if side == "BUY" else (entry - exit_price)
        trades.append({
            "date": day, "side": side, "entry": round(entry, 1),
            "sl": round(sl, 1), "target": round(target, 1),
            "result": result, "points": round(points, 1),
            "R": round(points / risk, 2),
        })
        break   # din ka sirf pehla setup

t = pd.DataFrame(trades)
if t.empty:
    print("Koi setup nahi mila")
else:
    print(t.to_string(index=False))
    print()
    print("Total trades :", len(t))
    print("Target hit   :", (t["result"] == "TARGET").sum())
    print("SL hit       :", (t["result"] == "SL").sum())
    print("Din khatam   :", (t["result"] == "OPEN").sum())
    print("Total points :", round(t["points"].sum(), 1))
    print("Total R      :", round(t["R"].sum(), 2))
    print("Average R    :", round(t["R"].mean(), 2))
