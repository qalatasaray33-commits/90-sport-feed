import json
import re
import time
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


def _try_mymemory(text):
    url = f"https://api.mymemory.translated.net/get?q={quote_plus(text[:280])}&langpair=en|tr"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
    data = json.loads(raw)
    translated = (data.get("responseData") or {}).get("translatedText", "").strip()
    if translated and translated.upper() != "QUERY LENGTH LIMIT EXCEEDED" and "MYMEMORY WARNING" not in translated.upper():
        return translated
    return ""


def _try_google_gtx(text):
    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=tr&dt=t&q={quote_plus(text[:280])}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
    data = json.loads(raw)
    return "".join(part[0] for part in data[0] if part and part[0]).strip()


def translate_tr(text):
    text = (text or "").strip()
    if not text:
        return ""
    if text in TR_CACHE:
        return TR_CACHE[text]

    for name, fn in (("mymemory", _try_mymemory), ("gtx", _try_google_gtx)):
        try:
            translated = fn(text)
            if translated and translated.lower() != text.lower():
