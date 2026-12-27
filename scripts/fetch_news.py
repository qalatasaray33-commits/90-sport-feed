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
    "Kayserispor", "Adana Demirspor", "Bodrum", "Antalyaspor",
    "Sivasspor", "Kasımpaşa", "Hatayspor",
]
TRANSFER_WORDS = [
    "transfer", "imza", "bonservis", "kiralık", "teklif",
    "görüşme", "anlaştı", "ayrıldı", "sözleşme", "resmi", "kadrosuna",
]
FOOTBALL_WORDS = TRANSFER_WORDS + [
    "futbol", "süper lig", "1. lig", "şampiyonlar ligi", "avrupa ligi",
    "konferans ligi", "derbi", "teknik direktör", "gol", "maç", "ilk 11",
    "puan durumu", "hakem", "tff", "fifa", "uefa", "milli takım",
]
EXCLUDE_WORDS = [
    "satranç", "koşu", "basketbol", "voleybol", "hentbol",
    "tenis", "güreş", "boks", "yüzme", "ralli", "formula",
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


def is_football_relevant(title, link, team):
    
