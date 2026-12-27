import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

RSS_FEEDS = [
    ("TRT Spor", "https://www.trtspor.com.tr/rss/anasayfa.xml"),
    ("NTV Spor", "https://www.ntvspor.net/rss"),
    ("beIN SPORTS", "https://tr.beinsports.com/rss"),
]

TEAMS = [
    "Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor",
    "Başakşehir", "Samsunspor", "Göztepe", "Eyüpspor",
    "Konyaspor", "Alanyaspor", "Rizespor", "Gaziantep",
    "Kayserispor", "Adana Demirspor", "Bodrum",
]

TRANSFER_WORDS = [
    "transfer", "imza", "bonservis", "k
