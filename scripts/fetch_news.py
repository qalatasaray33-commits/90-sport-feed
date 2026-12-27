import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

FEEDS = [
    ("TRT Spor", "https://www.trtspor.com.tr/rss/anasayfa.xml"),
    ("TRT Spor", "https://www.trtspor.com.tr/rss/futbol.xml"),
    ("NTV Spor", "https://www.ntvspor.net/rss"),
    ("NTV Spor", "https://www.ntvspor.net/rss/spor"),
    ("beIN SPORTS", "https://tr.beinsports.com/rss"),
    ("AA Spor", "https://www.aa.com.tr/tr/rss/default?cat=spor"),
]
TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Başakşehir", "Samsunspor", "Göztepe", "Eyüpspor",
    "Konyaspor", "Alanyaspor", "Rizespor", "Gaziantep",
    "Kayserispor", "Adana Demirspor", "Bodrum",
]
WORDS = [
    "transfer", "imza", "bonservis", "kiralık", "teklif",
    "görüşme", "anlaştı", "ayrıldı", "sözleşme", "resmi",
]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.google.com/",
}
OUT = Path(__file__).resolve().parent.parent / "data.json"


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def parse_dt(raw):
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def pick_team(title):
    low = title.lower()
    for t in TEAMS:
        if t.lower() in low:
            return t
    return "Genel"


def fetch_one(source, url, cutoff):
    req = urllib.request.Request(url, headers=HEADERS)
    out = []
    try:
        raw = urllib.request.urlopen(req, timeout=15).read()
        head = raw.lstrip()[:200].decode("utf-8", errors="ignore").lower()
        if "<html" in head or "<!doctype html" in head:
            raise ValueError("HTML dondu (XML degil)")
        root = ET.fromstring(raw)
        entries = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for i, el in enumerate(entries):
            title = clean(el.findtext("title") or el.findtext("{http://www.w3.org/2005/Atom}title"))
            link_el = el.find("{http://www.w3.org/2005/Atom}link")
            link = (el.findtext("link") or (link_el.attrib.get("href", "") if link_el is not None else "")).strip()
            raw_dt = el.findtext("pubDate") or el.findtext("{http://www.w3.org/2005/Atom}updated") or ""
            dt = parse_dt(raw_dt)
            if not title or not link:
                continue
            if dt and dt < cutoff:
                continue
            is_tr = any(w in title.lower() for w in WORDS)
            team = pick_team(title)
            t_str = dt.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m %H:%M") if dt else ""
            out.append({
                "id": abs(hash(f"{source}:{link}:{i}")) % 900000000 + 100000000,
                "type": "transfer" if is_tr else "news",
                "player": title[:140],
                "from": "Transfer / RSS" if is_tr else "Basın / RSS",
                "to": team,
                "team": team,
                "tier": "official" if source == "TRT Spor" else "rumor",
                "fee": "Transfer haberi" if is_tr else "Kulüp haberi",
                "source": source,
                "time": t_str,
                "url": link,
            })
        print(f"[OK] {source} ({url}): {len(out)}")
    except Exception as e:
        print(f"[WARN] {source} ({url}): {e}")
    return out


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=72)
    seen = set()
    items = []
    for source, url in FEEDS:
        for row in fetch_one(source, url, cutoff):
            if row["url"] in seen:
                continue
            seen.add(row["url"])
            items.append(row)
    if not items:
        print("[WARN] Kayit yok, mevcut data.json korundu")
        return
    payload = {"updatedAt": now.isoformat(), "items": items[:120]}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] {len(payload['items'])} kayit")


if __name__ == "__main__":
    main()
