"""מנצח הריצה היומית: אוסף -> מסנן -> מאמת מזהים -> כותב data/today.json + ארכיון -> שולח מייל."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from analyze_llm import analyze_articles
from fetch_markets import fetch_markets
from fetch_news import fetch_all_news
from send_email import send_daily_email
from verify_ids import attach_verified_ids

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
ARCHIVE_DIR = DATA_DIR / "archive"


def _load_columnists(sources_path: Path) -> list[dict]:
    cfg = json.loads(sources_path.read_text(encoding="utf-8"))
    out = []
    for i, c in enumerate(cfg.get("columnists", [])):
        out.append({
            "id": f"col-{i}",
            "region": c.get("region", "global"),
            "author": c.get("author", ""),
            "outlet": c.get("outlet", ""),
            "title": "עמוד טורים רשמי",
            "summary": "גישה ישירה לטורי הפרשנות והעומק של הכותב.",
            "access": c.get("access", "open"),
            "url": c.get("url", "#"),
        })
    return out


def main() -> None:
    now_il = dt.datetime.now(ZoneInfo("Asia/Jerusalem"))
    date_iso = now_il.strftime("%Y-%m-%d")
    date_heb = now_il.strftime("%d.%m.%Y")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    markets = fetch_markets()
    articles, blocked_count = fetch_all_news(CONFIG_DIR / "sources.json")
    analyzed = analyze_articles(articles)

    ratings = attach_verified_ids(
        analyzed.get("ratings", []),
        CONFIG_DIR / "verified_securities.json",
    )

    funds_cfg = json.loads((CONFIG_DIR / "funds_watchlist.json").read_text(encoding="utf-8"))

    today_payload = {
        "dateIso": date_iso,
        "dateLabel": f"מהדורת {date_heb}",
        "headline": analyzed.get("headline", "מבט כלכלי ובורסאי יומי"),
        "subline": analyzed.get("subline", ""),
        "blockedCount": blocked_count,
        "markets": markets,
        "trackerComparisons": funds_cfg.get("indices", {}),
        "ratings": ratings,
        "opportunities": analyzed.get("opportunities", []),
        "israelMacro": analyzed.get("israelMacro", []),
        "globalMacro": analyzed.get("globalMacro", []),
        "privateAssets": analyzed.get("privateAssets", []),
        "columnists": _load_columnists(CONFIG_DIR / "sources.json"),
    }

    (DATA_DIR / "today.json").write_text(json.dumps(today_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (ARCHIVE_DIR / f"{date_iso}.json").write_text(json.dumps(today_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # עדכון אינדקס הארכיון
    archive_dates = sorted([p.stem for p in ARCHIVE_DIR.glob("*.json")], reverse=True)[:30]
    (DATA_DIR / "index.json").write_text(json.dumps({"dates": archive_dates}, ensure_ascii=False, indent=2), encoding="utf-8")

    send_daily_email(today_payload, CONFIG_DIR / "delivery.json")
    print(f"[main] הסתיים בהצלחה עבור {date_iso} (נחסמו {blocked_count} פרסומות מפורשות).")


if __name__ == "__main__":
    main()
