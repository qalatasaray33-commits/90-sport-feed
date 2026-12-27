import json, re, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent.parent
OUT_TR, OUT_GLOBAL = ROOT / "data.json", ROOT / "data_global.json"

TR_FEEDS = [
    (s, f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=tr&gl=TR&ceid=TR:tr")
    for s, q in [
        ("TR Transfer", "futbol transfer haberleri OR bonservis OR kiralık"),
        ("Süper Lig", "Süper Lig OR Galatasaray OR Fenerbahçe OR Beşiktaş OR Trabzonspor"),
        ("Avrupa Futbolu", "Şampiyonlar Ligi OR Avrupa Ligi OR milli takım futbol"),
    ]
]
GLOBAL_FEEDS = [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("Guardian", "https://www.theguardian.com/football/rss"),
] + [
    (s, f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en")
    for s, q in [
        ("Global Transfer", "football transfer news OR confirmed signing OR loan deal"),
        ("Premier League", "Premier League transfer OR Arsenal OR Liverpool OR Manchester United OR Manchester City"),
        ("Europe Top 5", "Real Madrid OR Barcelona OR Bayern Munich OR Serie A OR PSG transfer"),
    ]
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor", "Başakşehir", "Samsunspor",
    "Göztepe", "Kasımpaşa", "Eyüpspor", "Arsenal", "Liverpool", "Manchester City",
    "Manchester United", "Chelsea", "Tottenham", "Real Madrid", "Barcelona",
    "Atletico Madrid", "Bayern Munich", "Dortmund", "PSG", "Inter", "AC Milan", "Juventus", "Napoli",
]
TRANSFER_WORDS = [
    "transfer", "imza", "bonservis", "kiralık", "teklif", "görüşme", "anlaştı",
    "ayrıldı", "sözleşme", "resmi", "kadrosuna", "signing", "signed", "loan", "bid", "deal", "fee", "contract", "medical",
]
FOOTBALL_WORDS = TRANSFER_WORDS + [
    "futbol", "süper lig", "şampiyonlar ligi", "avrupa ligi", "derbi", "gol", "maç",
    "football", "soccer", "premier league", "la liga", "serie a", "bundesliga", "champions league", "europa league", "goal", "match", "manager",
]
BAD_WORDS = [
    "satranç", "koşu", "maraton", "atletizm", "basketbol", "voleybol", "tenis", "boks",
    "yüzme", "formula", "ufc", "nba", "euroleague", "chess", "marathon", "tennis", "basketball", "golf", "cricket", "rugby", "f1",
]
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8"}
TR_CACHE = {}

def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()

def translate_tr(text):
    t = (text or "").strip()
    if not t:
        return ""
    if t in TR_CACHE:
        return TR_CACHE[t]
    endpoints = [
        f"https://api.mymemory.translated.net/get?q={quote_plus(t[:240])}&langpair=en|tr",
        f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=tr&dt=t&q={quote_plus(t[:240])}",
    ]
    for url in endpoints:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8).read().decode("utf-8", "ignore")
            d = json.loads(raw)
            out = ((d.get("responseData") or {}).get("translatedText") or "").strip() if isinstance(d, dict) else "".join(p[0] for p in d[0] if p and p[0]).strip()
            if out and "MYMEMORY WARNING" not in out.upper() and out.lower() != t.lower():
                TR_CACHE[t] = out
                return out
        except Exception:
            pass
    TR_CACHE[t] = t
    return t

def parse_dt(raw):
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw.strip())
        return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(timezone.utc)
    except Exception:
        return None

def pick_team(title):
    low = title.lower()
    return next((t for t in TEAMS if t.lower() in low), "Genel")

def is_football_relevant(title, link, team):
    text = f"{title} {link}".lower()
    if any(w in text for w in BAD_WORDS):
        return False
    return team != "Genel" or any(k in link.lower() for k in ("/football", "/soccer", "/futbol")) or any(w in text for w in FOOTBALL_WORDS)

def fetch_one(source, url, cutoff, is_global):
    out = []
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=15).read()
        if "<html" in raw.lstrip()[:200].decode("utf-8", "ignore").lower():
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
            is_tr = any(w in title.lower() for w in TRANSFER_WORDS)
            out.append({
                "id": abs(hash(f"{source}:{link}:{i}")) % 900000000 + 100000000,
                "type": "transfer" if is_tr else "news",
                "player": title[:140],
                "player_tr": title[:140] if not is_global else "",
                "from": "Transfer / RSS" if is_tr else "Basın / RSS",
                "to": team, "team": team,
                "tier": "official" if source == "BBC Sport" else "rumor",
                "fee": "Transfer haberi" if is_tr else "Kulüp haberi",
                "source": source,
                "time": dt.astimezone(tr_tz).strftime("%d.%m %H:%M") if dt else "",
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
        ok = 0
        for row in items:
            tr = translate_tr(row["player"])[:140]
            if tr and tr.lower() != row["player"].lower():
                ok += 1
            row["player_tr"] = tr
            time.sleep(0.15)
        print(f"[TR] {ok}/{len(items)} baslik cevrildi")
    out_path.write_text(json.dumps({"updatedAt": now.isoformat(), "items": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] {out_path.name}: {len(items)} kayit")

def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=72)
    build_feed(TR_FEEDS, OUT_TR, now, cutoff, is_global=False, limit=120)
    build_feed(GLOBAL_FEEDS, OUT_GLOBAL, now, cutoff, is_global=True, limit=60)

if __name__ == "__main__":
    main()
