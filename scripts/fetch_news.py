import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent.parent
OUT_TR = ROOT / "data.json"
OUT_GLOBAL = ROOT / "data_global.json"

TR_QUERIES = [
    ("TR Transfer", "futbol transfer haberleri OR bonservis OR kiralık"),
    ("Süper Lig", "Süper Lig OR Galatasaray OR Fenerbahçe OR Beşiktaş OR Trabzonspor"),
    ("Avrupa Futbolu", "Şampiyonlar Ligi OR Avrupa Ligi OR milli takım futbol"),
]

GLOBAL_QUERIES = [
    ("Global Transfer", "football transfer news OR confirmed signing OR loan deal"),
    ("Premier League", "Premier League transfer OR Arsenal OR Liverpool OR Manchester United OR Manchester City"),
    ("Europe Top 5", "Real Madrid OR Barcelona OR Bayern Munich OR Serie A OR PSG transfer"),
]

TR_FEEDS = [
    (src, f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=tr&gl=TR&ceid=TR:tr")
    for src, q in TR_QUERIES
]

GLOBAL_FEEDS = [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("Guardian", "https://www.theguardian.com/football/rss"),
] + [
    (src, f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    for src, q in GLOBAL_QUERIES
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Başakşehir", "Samsunspor", "Göztepe", "Kasımpaşa", "Eyüpspor",
    "Arsenal", "Liverpool", "Manchester City", "Manchester United",
    "Chelsea", "Tottenham", "Real Madrid", "Barcelona", "Atletico Madrid",
    "Bayern Munich", "Dortmund", "PSG", "Inter", "AC Milan", "Juventus", "Napoli",
]

TRANSFER_WORDS = [
    "transfer", "imza", "bonservis", "kiralık", "teklif", "görüşme", "anlaştı",
    "ayrıldı", "sözleşme", "resmi", "kadrosuna", "signing", "signed", "loan",
    "bid", "deal", "fee", "contract", "medical",
]

FOOTBALL_WORDS = TRANSFER_WORDS + [
    "futbol", "süper lig", "şampiyonlar ligi", "avrupa ligi", "derbi", "gol", "maç",
    "football", "soccer", "premier league", "la liga", "serie a", "bundesliga",
    "champions league", "europa league", "goal", "match", "manager",
]

BAD_WORDS = [
    "satranç", "koşu", "maraton", "atletizm", "basketbol", "voleybol", "tenis",
    "boks", "yüzme", "formula", "ufc", "nba", "euroleague", "chess", "marathon",
    "tennis", "basketball", "golf", "cricket", "rugby", "f1",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}

TR_CACHE = {}


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def translate_tr(text):
    text = (text or "").strip()
    if not text:
        return ""
    if text in TR_CACHE:
        return TR_CACHE[text]
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl=tr&dt=t&q={quote_plus(text[:280])}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
        data = json.loads(raw)
        translated = "".join(part[0] for part in data[0] if part and part[0]).strip()
        if translated:
            TR_CACHE[text] = translated
            return translated
    except Exception:
        pass
    TR_CACHE[text] = text
    return text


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


def fetch_one(source, url, cutoff, is_global):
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
        tr_tz = timezone(timedelta(hours=3))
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
            is_tr_transfer = any(w in title.lower() for w in TRANSFER_WORDS)
            t_str = dt.astimezone(tr_tz).strftime("%d.%m %H:%M") if dt else ""
            out.append({
                "id": abs(hash(f"{source}:{link}:{i}")) % 900000000 + 100000000,
                "type": "transfer" if is_tr_transfer else "news",
                "player": title[:140],
                "player_tr": title[:140] if not is_global else "",
                "from": "Transfer / RSS" if is_tr_transfer else "Basın / RSS",
                "to": team,
                "team": team,
                "tier": "official" if source == "BBC Sport" else "rumor",
                "fee": "Transfer haberi" if is_tr_transfer else "Kulüp haberi",
                "source": source,
                "time": t_str,
                "url": link,
            })
        print(f"[OK] {source}: {len(out)}")
    except Exception as e:
        print(f"[WARN] {source}: {e}")
    return out


def build_feed(feeds, out_path, now, cutoff, is_global, limit):
    seen, items = set(), []
    for source, url in feeds:
        for row in fetch_one(source, url, cutoff, is_global):
            if row["url"] not in seen:
                seen.add(row["url"])
                items.append(row)
    items.sort(key=lambda x: (0 if x["type"] == "transfer" else 1, 0 if x["team"] != "Genel" else 1))
    if not items:
        print(f"[WARN] {out_path.name}: kayit yok, mevcut korundu")
        return
    items = items[:limit]
    if is_global:
        for row in items:
            row["player_tr"] = translate_tr(row["player"])[:140]
    payload = {"updatedAt": now.isoformat(), "items": items}
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] {out_path.name}: {len(items)} kayit")


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=72)
    build_feed(TR_FEEDS, OUT_TR, now, cutoff, is_global=False, limit=120)
    build_feed(GLOBAL_FEEDS, OUT_GLOBAL, now, cutoff, is_global=True, limit=60)


if __name__ == "__main__":
    main()
