"""איסוף מדדי על ושינויים יומיים (שוק ההון)."""
from __future__ import annotations

SYMBOLS = [
    ("S&P 500", "^GSPC"),
    ("Nasdaq", "^IXIC"),
    ("ת״א 35", "^TA35.TA"),
    ("ת״א 125", "^TA125.TA"),
    ("USD / ILS", "ILS=X"),
    ("אג״ח 10Y ארה״ב", "^TNX"),
    ("זהב", "GC=F"),
    ("נפט Brent", "BZ=F"),
]


def fetch_markets() -> list[dict]:
    """מושך מדדים דרך yfinance; מחזיר רשימה ריקה במקרה תקלה כדי לא להפיל את הריצה."""
    results: list[dict] = []
    try:
        import yfinance as yf
    except Exception as exc:
        print(f"[fetch_markets] yfinance לא זמין: {exc}")
        return results

    for label, symbol in SYMBOLS:
        try:
            hist = yf.Ticker(symbol).history(period="5d")
            if hist is None or len(hist) < 2:
                continue
            prev_close = float(hist["Close"].iloc[-2])
            last_close = float(hist["Close"].iloc[-1])
            pct = ((last_close - prev_close) / prev_close) * 100.0 if prev_close else 0.0
            sign = "+" if pct >= 0 else ""
            results.append({
                "name": label,
                "value": f"{last_close:,.2f}",
                "change": f"{sign}{pct:.2f}%",
                "up": pct >= 0,
            })
        except Exception as exc:
            print(f"[fetch_markets] דילוג על {symbol}: {exc}")
    return results
