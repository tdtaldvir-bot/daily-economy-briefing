"""שליחת תקציר יומי במייל עם קישור לדף הנחיתה."""
from __future__ import annotations

import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


def send_daily_email(today_data: dict, delivery_config_path: Path) -> None:
    if not delivery_config_path.exists():
        return
    cfg = json.loads(delivery_config_path.read_text(encoding="utf-8"))
    if not cfg.get("send_email_enabled"):
        print("[send_email] שליחת מייל כבויה ב-config/delivery.json")
        return

    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
    recipients = [r for r in cfg.get("recipients", []) if r and "example.com" not in r]

    if not (smtp_host and smtp_user and smtp_pass and recipients):
        print("[send_email] חסרים פרטי SMTP או נמענים תקינים — מדלג על שליחה.")
        return

    site_url = cfg.get("site_url", "")
    hide_promo = bool(cfg.get("hide_suspected_promo_in_email", True))
    max_n = int(cfg.get("max_items_per_email_section", 4))

    ratings = [
        r for r in today_data.get("ratings", [])
        if not (hide_promo and r.get("promo_flag") == "suspected")
    ][:max_n]

    rows = "".join(
        f"<li><b>{r.get('stanceLabel','')}</b> — {r.get('name','')} "
        f"({r.get('security_id', 'לא אומת')}) — <a href='{r.get('url','#')}'>{r.get('house','מקור')}</a></li>"
        for r in ratings
    ) or "<li>אין המלצות חדשות היום.</li>"

    html = f"""
    <div dir="rtl" style="font-family:Arial,sans-serif;line-height:1.6;">
      <h2>{today_data.get('dateLabel','')} — {today_data.get('headline','')}</h2>
      <p>{today_data.get('subline','')}</p>
      <h3>המלצות בורסה ושינויי עלות בולטים</h3>
      <ul>{rows}</ul>
      <p><a href="{site_url}" style="font-weight:bold;">לפתיחת דף הנחיתה המלא (מותאם גם לנייד)</a></p>
    </div>
    """

    msg = EmailMessage()
    msg["Subject"] = f"{cfg.get('subject_prefix','מבט כלכלי יומי')} — {today_data.get('dateLabel','')}"
    msg["From"] = smtp_user
    msg["To"] = ", ".join(recipients)
    msg.set_content("פתחו את דף הנחיתה המלא לצפייה בסיכום: " + site_url)
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    print(f"[send_email] נשלח בהצלחה ל-{len(recipients)} נמענים.")
