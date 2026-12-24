"""עיבוד, סיכום בעברית, סימון חשד לתוכן ממומן ובניית JSON באמצעות Gemini API."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

SYSTEM_PROMPT = """אתה עורך כלכלי ובורסאי ביקורתי בעברית.
קבל רשימת כתבות גולמיות ממקורות מאושרים והחזר JSON תקני בלבד (ללא markdown) במבנה:
{
  "headline": "כותרת בוקר קצרה",
  "subline": "משפט מסכם אחד",
  "israelMacro": [{"id":"...","region":"israel","title":"...","summary":"2-3 משפטים","source":"...","access":"open|paywall","url":"URL מדויק מהקלט","promo_flag":"clean|suspected","promo_reason":""}],
  "globalMacro": [...],
  "ratings": [{"id":"...","region":"israel|global","assetType":"מניה|אג״ח|תעודת סל|קרן נאמנות","signalType":"analyst_rating|earnings_signal|credit_risk|fee_change","confidence":"high|medium|low","name":"...","ticker":"...","stance":"buy|sell|watch","stanceLabel":"תווית קצרה ומדויקת","hasFeeChange":false,"feeNote":"...","house":"שם הגוף הממליץ או מדד/דוח","summary":"2-3 משפטים כולל סיכון עיקרי","access":"open|paywall","url":"URL מדויק מהקלט","promo_flag":"clean|suspected","promo_reason":""}],
  "opportunities": [{"id":"...","region":"israel|global","title":"...","catalyst":"...","risk":"...","source":"...","access":"open|paywall","url":"URL מדויק מהקלט"}],
  "privateAssets": [{"id":"...","region":"israel|global","category":"...","signalType":"credit_risk|market_event","stance":"buy|sell|watch","stanceLabel":"...","title":"...","summary":"...","source":"...","access":"open|paywall","url":"URL מדויק מהקלט","promo_flag":"clean|suspected","promo_reason":""}]
}

כללי סיווג מחמירים (חובה):
1. הפרד במפורש בין סוגי איתות ב-signalType:
   - "analyst_rating": אך ורק אם מופיעה בכתבה המלצה/שדרוג/הורדה/שינוי מחיר יעד מגוף אנליזה מזוהה (בנק השקעות/בית השקעות). ציין את שם הגוף ב-house.
   - "earnings_signal": תוצאות רבעוניות (הפתעה לטובה/לרעה) ללא המלצת אנליסט רשמית — אל תשתמש במילים "המלצת קנייה" או "המלצת מכירה"; השתמש ב-stance="watch" (או "buy"/"sell" רק אם נאמר מפורשות) וב-stanceLabel כמו "תוצאות חזקות" / "תוצאות חלשות".
   - "credit_risk": קשיי גבייה, הסדר חוב, הורדת דירוג אשראי או אזהרת רווח חמורה. סמן stance="sell" ו-stanceLabel="סיכון אשראי".
   - "fee_change": שינוי מפורש בדמי ניהול של קרן/תעודת סל. סמן hasFeeChange=true ופרט את האחוז הישן מול החדש ב-feeNote.
2. אל תסמן תוכן של מועדוני מנויים (כגון CNBC Investing Club) כ-"analyst_rating" אובייקטיבי — סמן access="paywall", ואם אין בכתבה עמדה מאזנת סמן promo_flag="suspected" וכתוב נימוק ב-promo_reason.
3. אל תכלול תוכן שיווקי, "בשיתוף", מדור ממומן, פרסומת או משפיענים.
4. אם כתבה נשענת על דובר/יזם/מנהל קרן יחיד ללא דעה מאזנת, או מציינת תשואה צפויה ללא השוואת עלויות וסיכונים -> סמן promo_flag="suspected".
5. החזר רק קישורי url שהופיעו מילה במילה בקלט — לעולם אל תמציא URL או מספר נייר."""


PAYWALL_URL_PATTERNS = (
    "/investingclub/",
    "cnbc.com/pro/",
    "ft.com/",
    "wsj.com/",
    "themarker.com/",
    "bloomberg.com/news/",
)


def _enforce_access_rules(result: dict[str, Any]) -> dict[str, Any]:
    for key in ("israelMacro", "globalMacro", "ratings", "opportunities", "privateAssets", "columnists"):
        items = result.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").lower()
            if any(p in url for p in PAYWALL_URL_PATTERNS):
                item["access"] = "paywall"
    valid_signals = {"analyst_rating", "earnings_signal", "credit_risk", "fee_change"}
    for item in result.get("ratings", []) if isinstance(result.get("ratings"), list) else []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").lower()
        sig = item.get("signalType")
        if sig not in valid_signals:
            item["signalType"] = "fee_change" if item.get("hasFeeChange") else "earnings_signal"
        if item.get("confidence") not in ("high", "medium", "low"):
            item["confidence"] = "medium"
        if "/investingclub/" in url and item.get("signalType") == "analyst_rating":
            item["signalType"] = "earnings_signal"
            item["promo_flag"] = "suspected"
            if not item.get("promo_reason"):
                item["promo_reason"] = "תוכן מועדון מנויים (CNBC Investing Club) — אינו דירוג בנק השקעות"
        if not item.get("house"):
            item["house"] = "דיווח חדשותי / דוח" if item["signalType"] != "analyst_rating" else "גוף אנליזה (לבדיקה במקור)"
    return result


def _pick_models(api_key: str) -> list[str]:
    env_model = os.getenv("GEMINI_MODEL", "").strip()
    skip_words = ("tts", "image", "audio", "live", "embedding", "imagen", "veo", "lite")
    ordered: list[str] = []
    if env_model:
        ordered.append(env_model)
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        available = [
            m["name"].replace("models/", "")
            for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
            and "gemini" in m.get("name", "").lower()
            and not any(w in m.get("name", "").lower() for w in skip_words)
        ]
        # העדפה ברורה ל-flash עדכני ויציב, ואז שאר המודלים הזמינים בפועל
        flash = [m for m in available if "flash" in m.lower()]
        others = [m for m in available if m not in flash]
        for m in flash + others:
            if m not in ordered:
                ordered.append(m)
    except Exception as exc:
        print(f"[analyze_llm] לא הצליח לשלוף רשימת מודלים: {exc}")
        ordered.extend(["gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest"])
    return ordered[:10]


def analyze_articles(articles: list[dict]) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or not articles:
        return _fallback_structure(articles, reason="מצב בסיס (ללא מפתח GEMINI_API_KEY או ללא כתבות חדשות)")

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{
            "role": "user",
            "parts": [{"text": json.dumps(articles[:40], ensure_ascii=False)}]
        }],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json"
        }
    }

    last_error = ""
    for model in _pick_models(api_key):
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            print(f"[analyze_llm] הצלחה עם המודל: {model}")
            return _enforce_access_rules(json.loads(text))
        except urllib.error.HTTPError as exc:
            last_error = f"{model}: HTTP {exc.code}"
            print(f"[analyze_llm] ניסיון נכשל ({last_error})")
        except Exception as exc:
            last_error = f"{model}: {exc}"
            print(f"[analyze_llm] ניסיון נכשל ({last_error})")

    return _fallback_structure(articles, reason=f"כשל זמני ב-Gemini API ({last_error})")


def _fallback_structure(articles: list[dict], reason: str) -> dict[str, Any]:
    il, gl, priv = [], [], []
    for i, a in enumerate(articles[:18]):
        card = {
            "id": f"raw-{i}",
            "region": a.get("region", "global"),
            "title": a.get("title", ""),
            "summary": a.get("snippet", "") or "תקציר פתוח מהפיד — לכתבה המלאה באתר המקור.",
            "source": a.get("source", ""),
            "access": a.get("access", "open"),
            "url": a.get("url", "#"),
            "promo_flag": "clean",
            "promo_reason": "",
        }
        if a.get("category") == "private_assets":
            priv.append({**card, "category": "נדל״ן / אלטרנטיבי", "stance": "buy", "stanceLabel": "לסקירה"})
        elif a.get("category") == "israel_news":
            il.append(card)
        else:
            gl.append(card)
    return {
        "headline": "סיכום בורסאי יומי — עדכון מקורות ראשוני",
        "subline": reason,
        "israelMacro": il[:6],
        "globalMacro": gl[:6],
        "ratings": [],
        "opportunities": [],
        "privateAssets": priv[:4],
    }
