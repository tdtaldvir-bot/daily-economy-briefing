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
  "ratings": [{"id":"...","region":"israel|global","assetType":"מניה|אג״ח|תעודת סל|קרן נאמנות","name":"...","ticker":"...","stance":"buy|sell","stanceLabel":"...","hasFeeChange":false,"feeNote":"...","house":"...","summary":"2-3 משפטים כולל סיכון עיקרי","access":"open|paywall","url":"URL מדויק מהקלט","promo_flag":"clean|suspected","promo_reason":""}],
  "opportunities": [{"id":"...","region":"israel|global","title":"...","catalyst":"...","risk":"...","source":"...","access":"open|paywall","url":"URL מדויק מהקלט"}],
  "privateAssets": [{"id":"...","region":"israel|global","category":"...","stance":"buy|sell","stanceLabel":"...","title":"...","summary":"...","source":"...","access":"open|paywall","url":"URL מדויק מהקלט","promo_flag":"clean|suspected","promo_reason":""}]
}

כללי סינון חובה:
1. אל תכלול תוכן שיווקי, "בשיתוף", מדור ממומן, פרסומת או משפיענים.
2. אם כתבה נשענת על דובר/יזם/מנהל קרן יחיד ללא דעה מאזנת, או מציינת תשואה צפויה ללא השוואת עלויות וסיכונים -> סמן promo_flag="suspected" וכתוב נימוק קצר ב-promo_reason.
3. החזר רק קישורי url שהופיעו מילה במילה בקלט — לעולם אל תמציא URL או מספר נייר."""


def _pick_models(api_key: str) -> list[str]:
    env_model = os.getenv("GEMINI_MODEL", "").strip()
    candidates = [m for m in [env_model, "gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"] if m]
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        available = [
            m["name"].replace("models/", "")
            for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
            and "flash" in m.get("name", "").lower()
        ]
        for m in available:
            if m not in candidates:
                candidates.append(m)
    except Exception:
        pass
    return candidates[:6]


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
            return json.loads(text)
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
