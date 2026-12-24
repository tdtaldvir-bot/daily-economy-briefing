"""אימות קשיח של מספרי נייר / ISIN / Ticker — מונע המצאה או ניחוש על ידי מודל השפה."""
from __future__ import annotations

import json
from pathlib import Path


def attach_verified_ids(ratings: list[dict], mapping_path: Path) -> list[dict]:
    mapping = {}
    if mapping_path.exists():
        data = json.loads(mapping_path.read_text(encoding="utf-8"))
        mapping = data.get("by_ticker_or_name", {})

    verified_list: list[dict] = []
    for item in ratings:
        key_candidates = [
            str(item.get("ticker", "")).strip(),
            str(item.get("name", "")).strip(),
        ]
        matched = None
        for k in key_candidates:
            if k and k in mapping and k != "EXAMPLE_ONLY":
                matched = mapping[k]
                break

        if matched:
            item["security_id"] = matched.get("security_id", "")
            item["copy_value"] = matched.get("security_id", "")
            item["id_label"] = matched.get("id_label", "מס׳ נייר")
            item["exchange"] = matched.get("exchange", item.get("exchange", ""))
            item["currency"] = matched.get("currency", item.get("currency", ""))
            item["id_verified"] = True
        else:
            # לא מאפשרים למודל שפה להציג מספר לא מאומת כמאומת
            item["id_verified"] = False
            item.pop("security_id", None)
            item.pop("copy_value", None)

        verified_list.append(item)
    return verified_list
