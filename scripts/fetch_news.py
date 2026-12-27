import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

RSS_FEEDS = [
    ("TRT Spor", "https://www.trtspor.com.tr/rss/futbol.xml"),
    ("NTV Spor", "https://www.ntvspor.net/rss"),
    ("beIN SPORTS", "https://tr.beinsports.com/rss"),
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


