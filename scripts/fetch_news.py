import json, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

RSS_FEEDS = [("TRT Spor", "https://www.trtspor.com.tr/rss/anasayfa.xml"), ("NTV Spor", "https://www.ntvspor.net/rss"), ("beIN SPORTS", "https://tr.beinsports.com/rss")]
TEAMS = ["Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor", "Başakşehir", "Samsunspor", "Göztepe", "Eyüpspor", "Konyaspor", "Alanyaspor", "Rizespor", "Gaziantep", "Kayserispor", "Adana Demirspor", "Bodrum"]
TRANSFER_WORDS = ["transfer", "imza", "bonservis", "kiralık", "teklif", "görüşme", "anlaştı", "ayrıldı", "sözleşme", "resmi"]
OUTPUT_FILE = Path(__file__).resolve().parent.parent / "data.json"

def clean_html(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()

def parse_pub_date(raw):
    if not raw: return None
    try:
        dt = parsedate_to_datetime(raw.strip())
        return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(timezone.utc)
    except Exception: return None

def detect_team(title):
    low = title.lower()
    return next((t for t in TEAMS if t.lower() in low), "Genel")

def fetch_feed(source, url, cutoff):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/rss+xml,application/xml,text/xml,*/*"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as r: root = ET.fromstring(r.read())
        for i, e in enumerate(root.findall(".//item")):
