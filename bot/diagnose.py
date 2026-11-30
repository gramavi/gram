import os, sys, re, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
import liga
from instagram import InstagramAPI
api = InstagramAPI(os.environ["IG_TOKEN"], os.environ["IG_USER_ID"])
def maske(t):
    o = []
    for ch in t:
        if ch.isalpha(): o.append("A" if ch.isupper() else "a")
        elif ch.isdigit(): o.append("0")
        elif ch in " \n.,!?:;-'\"#@&()": o.append(ch if ch != "\n" else "⏎")
        else: o.append("<" + unicodedata.name(ch, hex(ord(ch)))[:18] + ">")
    return "".join(o)
for m in api.medien()[:10]:
    for c in api.kommentare(m["id"]):
        if c["id"] == "18118119083179570":
            t = c.get("text") or ""
            print("MASKE", maske(t))
            w = t.split()
            print("ERSTES WORT", w[0] if w else "", "| Wortlaengen", [len(x) for x in w])
