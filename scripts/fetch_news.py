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
    "Kayseris
