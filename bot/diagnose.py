"""Diagnose: zeigt für die neuesten Beiträge, welche Kommentare der Bot sieht (ohne Namen/Text)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import liga
from instagram import InstagramAPI as Instagram
api = Instagram(os.environ["IG_TOKEN"], os.environ["IG_USER_ID"])
for m in api.medien()[:10]:
    ks = api.kommentare(m["id"])
    print("POST", m["timestamp"], "#gl" if "#gramleagues" in (m.get("caption") or "").lower() else "", "Kommentare:", len(ks))
    for c in ks:
        st, name = liga.parse_team(c.get("text"))
        print("   ", c["timestamp"], "team=" + str(st), "laenge=" + str(len(c.get("text") or "")))
