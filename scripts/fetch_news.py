import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

RSS_FEEDS = [
    ("NTV Spor", "https://www.ntvspor.net/rss"),
    ("TRT Spor", "https://www.trtspor.com.tr/rss/futbol.xml"),
    ("Fotomaç", "https://www.fotomac.com.tr/rss/anasayfa.xml"),
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Başakşehir", "Samsunspor", "Göztepe", "Kasımpaşa",
    "Eyüpspor", "Konyaspor", "Alanyaspor", "Antalyaspor",
    "Rizespor", "Gaziantep", "Kayserispor", "Hatayspor",
    "Adana Demirspor", "Bodrum",
]

TRANSFER_WORDS = [
    "transfer", "teklif", "bonservis", "kiralık", "sözleşme",
    "imza", "görüşme", "iddia", "anlaştı", "gündem",
]

MAX_AGE_HOURS = 72


def tr_lower(text):
    return text.replace("İ", "i").replace("I", "ı").lower()


def parse_pub_date(node):
    raw = (node.findtext("pubDate") or "").strip()
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def format_time_label(dt):
    if not dt:
        return "Güncel"
    tr_dt = dt.astimezone(timezone(timedelta(hours=3)))
    return tr_dt.strftime("%d.%m %H:%M")


def fetch_rss(source_name, url):
    items = []
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (90PlusSportBot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_data = resp.read()
    root = ET.fromstring(xml_data)

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(hours=MAX_AGE_HOURS)

    for node in root.findall(".//item")[:30]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title:
            continue

        lower_title = tr_lower(title)
        matched_team = next((t for t in TEAMS if tr_lower(t) in lower_title), None)
        if not matched_team:
            continue

        pub_dt = parse_pub_date(node)
        is_fresh = True if pub_dt is None else (pub_dt >= cutoff)
        is_transfer = any(w in lower_title for w in TRANSFER_WORDS)
        tier = "tier1" if source_name in ("TRT Spor", "NTV Spor") else "rumor"

        items.append({
            "id": abs(hash(link or title)) % 1000000000,
            "type": "transfer" if is_transfer else "news",
            "player": title,
            "from": "Basın / RSS",
            "to": matched_team,
            "team": matched_team,
            "tier": tier,
            "fee": "Transfer haberi" if is_transfer else "Kulüp haberi",
            "source": source_name,
            "time": format_time_label(pub_dt),
            "url": link,
            "_ts": pub_dt.timestamp() if pub_dt else 0,
            "_fresh": is_fresh,
        })

    print(f"{source_name}: {len(items)} haber")
    return items


def main():
    all_items = []
    for name, url in RSS_FEEDS:
        try:
            all_items.extend(fetch_rss(name, url))
        except Exception as e:
            print(f"{name} hata:", e)

    fresh_items = [x for x in all_items if x.get("_fresh", False)]
    pool = fresh_items if fresh_items else all_items
    pool.sort(key=lambda x: x.get("_ts", 0), reverse=True)

    seen = set()
    unique = []
    for x in pool:
        key = re.sub(r"\W+", "", tr_lower(x["player"]))[:40]
        if key in seen:
            continue
        seen.add(key)
        clean_item = {k: v for k, v in x.items() if k not in ("_ts", "_fresh")}
        unique.append(clean_item)

    payload = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "items": unique[:50],
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
