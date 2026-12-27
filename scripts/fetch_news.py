import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

RSS_FEEDS = [
    ("NTV Spor", "https://www.ntvspor.net/rss"),
    ("TRT Spor", "https://www.trtspor.com.tr/rss/guncel.rss"),
    ("Fotomaç", "https://www.fotomac.com.tr/rss/anasayfa.xml"),
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Başakşehir", "Samsunspor", "Göztepe", "Kasımpaşa",
    "Eyüpspor", "Konyaspor", "Alanyaspor", "Antalyaspor",
    "Rizespor", "Gaziantep", "Kayserispor", "Hatayspor",
    "Adana Demirspor", "Bodrum"
]

TRANSFER_WORDS = [
    "transfer", "teklif", "bonservis", "kiralık", "sözleşme",
    "imza", "görüşme", "iddia", "anlaştı", "gündem"
]

def fetch_rss(source_name, url):
    items = []
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_data = resp.read()
    root = ET.fromstring(xml_data)
    for node in root.findall(".//item")[:20]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title:
            continue
        matched_team = next((t for t in TEAMS if t.lower() in title.lower()), None)
        if not matched_team:
            continue
        low = title.lower()
        is_transfer = any(w in low for w in TRANSFER_WORDS)
        tier = (
            "strong" if ("anlaştı" in low or "imza" in low or "resmi" in low)
            else ("rumor" if is_transfer else "tier1")
        )
        items.append({
            "id": abs(hash(link or title)) % 10**10,
            "type": "transfer" if is_transfer else "news",
            "player": title,
            "from": "Basın / RSS",
            "to": matched_team,
            "team": matched_team,
            "tier": tier,
            "fee": "Transfer haberi" if is_transfer else "Kulüp haberi",
            "source": source_name,
            "time": "Güncel",
            "url": link
        })
    return items

def main():
    all_items = []
    for name, url in RSS_FEEDS:
        try:
            all_items.extend(fetch_rss(name, url))
        except Exception as e:
            print(f"{name} hata:", e)

    seen = set()
    unique = []
    for x in all_items:
        key = re.sub(r"\W+", "", x["player"].lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(x)

    payload = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "items": unique[:50]
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
