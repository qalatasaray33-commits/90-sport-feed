import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

QUERIES = [
    ("Global Transfer", "football transfer news OR confirmed signing", "en-US", "US", "US:en"),
    ("Global Football", "Champions League OR Premier League OR La Liga", "en-US", "US", "US:en"),
    ("TR Futbol", "Süper Lig transfer OR Galatasaray OR Fenerbahçe OR Beşiktaş", "tr", "TR", "TR:tr"),
]

FEEDS = [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("Sky Sports", "https://www.skysports.com/rss/11095"),
    ("Guardian", "https://www.theguardian.com/football/rss"),
    ("ESPN", "https://www.espn.com/espn/rss/soccer/news"),
    ("UEFA", "https://www.uefa.com/rssfeed/uefachampionsleague/rss.xml"),
] + [
    (
        src,
        f"https://news.google.com/rss/search?q={quote_plus(q)}&hl={hl}&gl={gl}&ceid={ceid}",
    )
    for src, q, hl, gl, ceid in QUERIES
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Arsenal", "Liverpool", "Manchester City", "Manchester United",
    "Chelsea", "Tottenham", "Real Madrid", "Barcelona",
    "Atletico Madrid", "Bayern Munich", "Dortmund", "PSG",
    "Inter", "AC Milan", "Juventus", "Napoli",
]

TRANSFER_WORDS = [
    "transfer", "imza", "bonservis", "kiralık", "teklif", "anlaştı", "sözleşme",
    "signing", "signed", "loan", "bid", "deal", "fee", "contract", "medical", "fabricio",
]

FOOTBALL_WORDS = TRANSFER_WORDS + [
    "futbol", "süper lig", "şampiyonlar ligi", "derbi", "gol", "maç", "tff", "uefa",
    "football", "soccer", "premier league", "la liga", "serie a", "bundesliga",
    "champions league", "europa league", "goal", "match", "manager", "coach",
]

BAD_WORDS = [
    "satranç", "koşu", "maraton", "atletizm", "yıldırım", "basketbol", "voleybol",
    "hentbol", "tenis", "güreş", "boks", "yüzme", "ralli", "formula", "ufc", "nba",
    "chess", "marathon", "tennis", "basketball", "golf", "cricket", "rugby", "f1",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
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


def is_football_relevant(title, link, team):
    text = f"{title} {link}".lower()
    if any(w in text for w in BAD_WORDS):
        return False
    if team != "Genel" or "/football" in link.lower() or "/soccer" in link.lower() or "/futbol" in link.lower():
        return True
    return any(w in text for w in FOOTBALL_WORDS)


def fetch_one(source, url, cutoff):
    req = urllib.request.Request(url, headers=HEADERS)
    out = []
    try:
        raw = urllib.request.urlopen(req, timeout=15).read()
        head = raw.lstrip()[:200].decode("utf-8", errors="ignore").lower()
        if "<html" in head or "<!doctype html" in head:
            raise ValueError("HTML dondu")
        root = ET.fromstring(raw)
        ns = "{http://www.w3.org/2005/Atom}"
        entries = root.findall(".//item") or root.findall(f".//{ns}entry")
        for i, el in enumerate(entries):
            title = clean(el.findtext("title") or el.findtext(f"{ns}title"))
            le = el.find(f"{ns}link")
            link = (el.findtext("link") or (le.attrib.get("href", "") if le is not None else "")).strip()
            dt = parse_dt(el.findtext("pubDate") or el.findtext(f"{ns}updated") or "")
            if not title or not link or (dt and dt < cutoff):
                continue
            team = pick_team(title)
            if not is_football_relevant(title, link, team):
                continue
            is_tr = any(w in title.lower() for w in TRANSFER_WORDS)
            tr_tz = timezone(timedelta(hours=3))
            t_str = dt.astimezone(tr_tz).strftime("%d.%m %H:%M") if dt else ""
            out.append({
                "id": abs(hash(f"{source}:{link}:{i}")) % 900000000 + 100000000,
                "type": "transfer" if is_tr else "news",
                "player": title[:140],
                "from": "Transfer / RSS" if is_tr else "Press / RSS",
                "to": team,
                "team": team,
                "tier": "official" if source in ("UEFA", "BBC Sport") else "rumor",
                "fee": "Transfer news" if is_tr else "Club news",
                "source": source,
                "time": t_str,
                "url": link,
            })
        print(f"[OK] {source}: {len(out)}")
    except Exception as e:
        print(f"[WARN] {source}: {e}")
    return out


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=72)
    seen, items = set(), []
    for source, url in FEEDS:
        for row in fetch_one(source, url, cutoff):
            if row["url"] not in seen:
                seen.add(row["url"])
                items.append(row)
    items.sort(key=lambda x: (0 if x["type"] == "transfer" else 1, 0 if x["team"] != "Genel" else 1))
    if not items:
        print("[WARN] Kayit yok, mevcut data.json korundu")
        return
    payload = {"updatedAt": now.isoformat(), "items": items[:150]}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] {len(payload['items'])} kayit")


if __name__ == "__main__":
    main()
