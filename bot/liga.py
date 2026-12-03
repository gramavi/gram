"""Gramleagues – game rules.

Pure logic, no network: positions, subs, levels, fans, stadium,
season window, tournament. State is a plain dict stored as JSON
(data/state.json). Identifiers are German, all player-facing text is English.
"""
import math
import random
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Zurich")

# --- Positionen -------------------------------------------------------------
POSITIONEN = {"GK": 1, "LB": 1, "RB": 1, "CB": 2, "CM": 3, "LW": 1, "RW": 1, "ST": 1}
SLOTS = ["GK", "LB", "CB1", "CB2", "RB", "CM1", "CM2", "CM3", "LW", "ST", "RW"]
POS_REIHENFOLGE = ["GK", "LB", "RB", "CB", "CM", "LW", "RW", "ST"]
# German codes are accepted too
ALIAS = {"TW": "GK", "LV": "LB", "RV": "RB", "IV": "CB", "ZM": "CM", "LF": "LW", "RF": "RW", "LA": "LW", "RA": "RW"}
DE = {"GK": "TW", "LB": "LV", "RB": "RV", "CB": "IV", "CM": "ZM", "LW": "LF", "RW": "RF", "ST": "ST"}
POS_LISTE = "TW, LV, IV, RV, ZM, LF, RF, ST"


def slot_pos(slot):
    return slot.rstrip("0123456789")


def slots_fuer(pos):
    return [s for s in SLOTS if slot_pos(s) == pos]


# --- Level & Stadion --------------------------------------------------------
# Likes on your reply -> level 0..20 (level 20 at 500 likes)
LEVEL_AB = [2, 5, 10, 20, 30, 45, 60, 80, 100, 125, 150, 180, 210, 245, 280, 320, 360, 405, 450, 500]
LEVEL_SCHWELLEN = [(ab, i + 1) for i, ab in enumerate(LEVEL_AB)]


def level(likes):
    return sum(1 for ab in LEVEL_AB if (likes or 0) >= ab)


STADIEN = [
    {"stufe": 1, "name": "Bolzplatz", "voll": 100},
    {"stufe": 2, "name": "Sportplatz", "voll": 250},
    {"stufe": 3, "name": "Stadion", "voll": 500},
    {"stufe": 4, "name": "Grossstadion", "voll": 1000},
    {"stufe": 5, "name": "Megastadion", "voll": 2000},   # top level from 1000 fans; seats shown up to 2000
]


def stufe_fuer_fans(fans):
    stufe = 1
    for st in STADIEN[:-1]:
        if fans >= st["voll"]:
            stufe = st["stufe"] + 1
    return stufe


def stadion(stufe):
    return STADIEN[stufe - 1]


# Jede Stadionstufe gibt jedem Spieler +1 Punkt (Bolzplatz +1 ... Megastadion +5)
BONUS_PRO_STUFE = 1


def bonus(team):
    return BONUS_PRO_STUFE * team.get("max_stufe", 1)


def punkte(m, team):
    """Strength points of a player: level from likes (0-20) + stadium bonus (1-5), max 25."""
    return level(m["likes"]) + bonus(team)


# --- Ergebnis ---------------------------------------------------------------
def ergebnis(staerke_a, staerke_b):
    d = abs(staerke_a - staerke_b)
    if d == 0:
        return (1, 1)
    if d <= 10:
        w, l = 1, 0
    elif d <= 25:
        w, l = 2, 1
    elif d <= 45:
        w, l = 2, 0
    else:
        w, l = 3, 0
    return (w, l) if staerke_a > staerke_b else (l, w)


# --- Zeit -------------------------------------------------------------------
def iso(dt):
    return dt.astimezone(TZ).isoformat()


def parse_zeit(text):
    """ISO-Zeit oder Instagram-Format (2026-11-11T14:00:00+0000)."""
    if text is None:
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z")


def saison_fenster(now, naechster=False):
    """Season = calendar month (Zurich time).

    Sign-up from the 1st at 00:00 until the second-to-last day at 23:59.
    Tournament on the last day: groups 14:00, playoffs 18:00, podium 20:00. Season ends 23:59.
    """
    local = now.astimezone(TZ)

    def fenster(jahr, monat):
        start = datetime(jahr, monat, 1, 0, 0, tzinfo=TZ)
        naechster = datetime(jahr + (monat == 12), monat % 12 + 1, 1, tzinfo=TZ)
        letzter = (naechster - timedelta(days=1)).date()
        vorletzter = letzter - timedelta(days=1)

        def am(d, h, m):
            return datetime(d.year, d.month, d.day, h, m, tzinfo=TZ)

        vormonat_letzter = start.date() - timedelta(days=1)
        return {
            "start": iso(start),
            # Kommentare zählen schon ab dem Anmeldeschluss des Vormonats (Turniertag gehört zur neuen Saison)
            "anmeldung_ab": iso(am(vormonat_letzter - timedelta(days=1), 23, 59)),
            "anmeldeschluss": iso(am(vorletzter, 23, 59)),
            "ende": iso(am(letzter, 23, 59)),
            "reveal": {"gruppen": iso(am(letzter, 14, 0)), "playoffs": iso(am(letzter, 18, 0)), "final": iso(am(letzter, 20, 0))},
        }

    f = fenster(local.year, local.month)
    if naechster or local >= datetime.fromisoformat(f["ende"]):
        f = fenster(local.year + (local.month == 12), local.month % 12 + 1)
    return f


# --- Kommentare lesen ---------------------------------------------------------
TEAM_RE = re.compile(r"^\s*team(?:\s*name)?(?:\s*[:\-–]\s*|\s+)(.+?)\s*$", re.I | re.S)
NAME_TEIL = re.compile(r"^[\w .'&\-]+")
NAME_OK = re.compile(r"^[\w .'&\-]{3,20}$")
SPERRWOERTER = {"fuck", "shit", "cunt", "bitch", "nazi", "whore", "slut", "pussy", "retard", "faggot", "nigger", "nigga", "kys",
                "arsch", "fick", "hure", "wichser", "fotze", "schlampe", "missgeburt", "spast", "schwuchtel", "neger", "bastard", "heil hitler", "sieg heil"}
# Nur am Wortanfang prüfen, damit z. B. "Churer FC" nicht wegen "hure" hängen bleibt
SPERR_RE = re.compile(r"(?<![a-zäöüß])(" + "|".join(sorted((re.escape(w) for w in SPERRWOERTER), key=len, reverse=True)) + ")", re.I)


def unangebracht(text):
    return bool(SPERR_RE.search(text or ""))
MENTION_RE = re.compile(r"^(?:@[\w.]+[\s,:]*)+")


VEREIN_VORNE = r"(?:fc|sc|ac|as|sv|fk|sk|bsc|vfb|vfl|tsv|sg|spvgg|cf|cd|ud|ssc|esv|fsv|vfr|tsg|tus|ssv|djk|mtv|tv|fv|sv|bv|psv|rsv|post|eintr|1\.\s?fc|real|inter|atletico|atlético|sporting|dynamo|dinamo|union|olympique|borussia|eintracht|fortuna|racing|athletic|young)"
VEREIN_HINTEN = r"(?:fc|sc|cf|united|city|club|04|05|09|1899|1900)"
VEREIN_RE = re.compile(rf"^(?:{VEREIN_VORNE}\s+\S.*|.*\S\s+{VEREIN_HINTEN})$", re.I)


LABEL_WOERTER = {"position", "pos", "psition", "positon", "name", "kapitän", "kapitaen", "captain", "trainer", "spieler", "rolle", "ich", "und", "wir"}
KUERZEL_GROSS = {"fc", "sc", "ac", "as", "sv", "fk", "sk", "bsc", "tsv", "sg", "cf", "cd", "ud", "ssc", "fsv", "esv", "tsg", "ssv", "djk", "mtv", "tv", "fv", "bv", "psv", "rsv"}


def _name_putzen(name):
    w = name.split()
    # "TSV Gruiten Position" -> "TSV Gruiten"; "FC Sturm" bleibt (mind. 2 Wörter übrig)
    while len(w) > 2 and (w[-1].lower() in LABEL_WOERTER or w[-1].lower() in WORT_POS):
        w.pop()
    w = [x.upper() if x.lower() in KUERZEL_GROSS else x for x in w]
    return " ".join(w)


def _vereinsname(text):
    zeile = (text or "").strip().split("\n")[0]
    teil = NAME_TEIL.match(zeile)
    if not teil:
        return None, None
    name = " ".join(teil.group(0).split()).strip(" .-'&")
    nachher = zeile[teil.end():].lstrip()
    # "Fc Niedersachsen ich spiele als stürmer": Name endet beim ersten kleingeschriebenen Wort
    woerter = name.split()
    k = 0
    while k < len(woerter) and (woerter[k][0].isupper() or woerter[k][0].isdigit() or woerter[k].lower() in KUERZEL_GROSS or re.fullmatch(VEREIN_VORNE, woerter[k], re.I)):
        k += 1
    if 0 < k < len(woerter):
        rest = " ".join(woerter[k:]) + " " + nachher
        # der Rest muss eine Position (für den Gründer) enthalten, sonst ist es ein normaler Satz
        if zuordnungen(rest)[0] is None:
            return None, None
        name, nachher = " ".join(woerter[:k]), ""
    # Nach dem Namen darf nur Deko (Emojis, Satzzeichen) oder eine @-Erwähnung folgen:
    # "FC Galaxy 🔥" und "FC Galaxy @freund ZM? Ich IV" ja, "FC Basel ist mein Lieblingsverein" nein
    if nachher.startswith("@"):
        nachher = ""
    name = _name_putzen(name)
    if re.search(r"[A-Za-zÀ-ÿ0-9]", nachher) or not VEREIN_RE.match(name) or len(name.split()) > 3:
        return None, None
    if not NAME_OK.match(name) or "_" in name or unangebracht(name):
        return None, None
    return "ok", name


def parse_team(text):
    """Gibt (status, name) zurück: ('ok', name), ('ungueltig', name) oder (None, None)."""
    sauber = MENTION_RE.sub("", (text or "").strip())
    m = TEAM_RE.match(sauber)
    if not m:
        # Ohne das Wort TEAM: Vereinsnamen wie "FC Galaxy", "Galaxy FC" oder "Real Nordstern" zählen auch –
        # aber nur, wenn der ganze Kommentar ein gültiger Name ist (sonst ist es ein normaler Kommentar).
        status, name = _vereinsname(sauber)
        return (status, name) if status == "ok" else (None, None)
    rest = m.group(1).strip().split("\n")[0]
    # "Team Name: FC Galaxy" / "Teamname: ..." / Anführungszeichen
    rest = re.sub(r"^(?:name|namen|heisst|heißt)\s*[:\-–]?\s*", "", rest, flags=re.I).strip()
    rest = rest.strip("\"'„“”«»‹›‚‘’` ")
    # Name endet beim ersten Emoji, Satzzeichen (! ? , : ;) oder Hashtag: "TEAM FC Basel 🔥 wer macht mit?" -> "FC Basel"
    teil = NAME_TEIL.match(rest)
    name = " ".join((teil.group(0) if teil else rest).split()).strip(" .-'&")
    name = _name_putzen(name)
    if len(name) > 20:
        # Ab einer Beschriftung wie "Kapitän: ..." oder "Position: ..." gehört nichts mehr zum Namen
        vor = re.split(r"\s+[^\s:]+\s*:", rest)[0]
        t2 = NAME_TEIL.match(vor)
        n2 = " ".join((t2.group(0) if t2 else "").split()).strip(" .-'&")
        if 3 <= len(n2) <= 20:
            name = n2
    if len(name) > 20:
        # "Team FC Galaxy wir suchen noch einen Torwart" -> Name = Wörter bis zum ersten kleingeschriebenen Wort
        woerter = []
        for w in name.split():
            if not (w[0].isupper() or w[0].isdigit() or re.fullmatch(VEREIN_VORNE + r"|" + VEREIN_HINTEN, w, re.I)):
                break
            woerter.append(w)
        kurz = " ".join(woerter)
        while len(kurz) > 20 and " " in kurz:  # notfalls hintere Wörter weglassen
            kurz = kurz.rsplit(" ", 1)[0]
        if 3 <= len(kurz) <= 20:
            name = kurz
    if not NAME_OK.match(name) or "_" in name:
        return "ungueltig", name
    if unangebracht(name):
        return "gesperrt", name
    return "ok", name


POS_WOERTER = {
    "GK": ["tw", "gk", "torwart", "torhüter", "torhueter", "goalie", "goali", "goalkeeper", "keeper", "goaly"],
    "LB": ["lv", "lb", "linksverteidiger", "linker verteidiger", "verteidiger links"],
    "RB": ["rv", "rb", "rechtsverteidiger", "rechter verteidiger", "verteidiger rechts"],
    "CB": ["iv", "cb", "innenverteidiger", "verteidiger", "verteidigung", "abwehr", "innenverteidigung"],
    "CM": ["zm", "cm", "mittelfeld", "mittelfeldspieler", "zentrales mittelfeld", "zentrale mittelfeld", "zentral", "dm", "om", "zdm", "zom"],
    "LW": ["lf", "la", "lw", "linksflügel", "linksfluegel", "linksaussen", "linksaußen", "linker flügel", "linker fluegel", "flügel links", "linkes mittelfeld", "lm"],
    "RW": ["rf", "ra", "rw", "rechtsflügel", "rechtsfluegel", "rechtsaussen", "rechtsaußen", "rechter flügel", "rechter fluegel", "flügel rechts", "rechtes mittelfeld", "rm"],
    "ST": ["st", "sturm", "stürmer", "stuermer", "striker", "mittelstürmer", "angriff", "angreifer", "mst"],
}
WORT_POS = {w: p for p, ws in POS_WOERTER.items() for w in ws}
TOKEN_RE = re.compile(r"@[\w.]+|[\wÀ-ÿ]+", re.I)


def zuordnungen(text):
    """Liest Positionen aus freiem Text.

    Gibt (eigene, andere) zurück: eigene = ('pos', POS) / ('fan', None) / None für den Verfasser,
    andere = [(user, POS)] für Erwähnungen wie "@freund ZM".
    "FC Galaxy @amef.11 ZM? Ich IV" -> (('pos', 'CB'), [('amef.11', 'CM')])
    """
    toks = TOKEN_RE.findall(text or "")
    eigene, andere, offen = None, [], None   # offen = zuletzt erwähnter User, der noch keine Position hat
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.startswith("@"):
            offen = t[1:].rstrip(".")
            i += 1
            continue
        tl = t.lower()
        zwei = (tl + " " + toks[i + 1].lower()) if i + 1 < len(toks) else ""
        if zwei in WORT_POS:
            pos, i = WORT_POS[zwei], i + 2
        elif tl in WORT_POS:
            pos, i = WORT_POS[tl], i + 1
        elif tl == "fan":
            if offen is None and eigene is None:
                eigene = ("fan", None)
            offen = None
            i += 1
            continue
        else:
            if tl in ("ich", "und", "mich", "me", "i"):
                offen = None   # "Ich IV" -> gehört dem Verfasser
            i += 1
            continue
        if offen:
            if offen.lower() not in [u.lower() for u, _ in andere]:
                andere.append((offen, pos))
            offen = None
        elif eigene is None:
            eigene = ("pos", pos)
    return eigene, andere


def parse_antwort(text):
    t = MENTION_RE.sub("", (text or "").strip()).strip().upper()
    if t == "FAN":
        return "fan", None
    t = ALIAS.get(t, t) or t
    if t in POSITIONEN:
        return "pos", t
    # @-Erwähnungen ganz vorne setzt Instagram beim Antworten oft selbst ein -> gehören nicht zur Position
    ohne = re.sub(r"^\s*(?:@[\w.]+[\s,:]*)+", "", text or "")
    eigene, _ = zuordnungen(ohne)
    if eigene:
        return eigene
    return "ungueltig", None


# --- Zustand ----------------------------------------------------------------
def neuer_zustand():
    return {
        "version": 1,
        "saison": None,
        "teams": {},
        "verarbeitet": {},
        "team_kommentare": {},
        "turnier": None,
        "shoutout": False,
        "archiv": [],
        "aktionen": [],
    }


def neues_team(comment, name, media_id):
    return {
        "id": comment["id"],
        "name": name,
        "gruender": comment.get("username"),
        "erstellt": comment["timestamp"],
        "media_id": media_id,
        "likes": comment.get("like_count", 0) or 0,
        "fans_benannt": [],
        "slots": {s: {"stamm": None, "aw": None} for s in SLOTS},
        "max_stufe": 1,
        "behalten": 0,
        "aufgeloest": False,
    }


def team_fans(team):
    return (team.get("likes") or 0) + len(team["fans_benannt"])


def stammelf_anzahl(team):
    return sum(1 for s in SLOTS if team["slots"][s]["stamm"])


def ist_komplett(team):
    return stammelf_anzahl(team) == len(SLOTS)


def aktive_teams(state):
    return [t for t in state["teams"].values() if not t.get("aufgeloest")]


def spieler_team(state, user):
    u = user.lower()
    for t in aktive_teams(state):
        for s in SLOTS:
            for rolle in ("stamm", "aw"):
                m = t["slots"][s][rolle]
                if m and m["user"].lower() == u:
                    return t
    return None


def fan_team(state, user):
    u = user.lower()
    for t in aktive_teams(state):
        if any(f["user"].lower() == u for f in t["fans_benannt"]):
            return t
    return None


def freie_positionen(team):
    frei = []
    for pos in POS_REIHENFOLGE:
        for s in slots_fuer(pos):
            if not team["slots"][s]["stamm"] or not team["slots"][s]["aw"]:
                frei.append(pos)
                break
    return frei


def _antwort(state, team_id, text, wichtig=False):
    # wichtig = Antworten rund ums Gründen eines Teams; die schickt der Bot auch, wenn sonstige Antworten aus sind
    state["aktionen"].append({"typ": "antwort", "comment_id": team_id, "text": text, "wichtig": wichtig})


def _ausblenden(state, comment_id):
    state["aktionen"].append({"typ": "ausblenden", "comment_id": comment_id})


# --- Verarbeitung -----------------------------------------------------------
def team_kommentar_verarbeiten(state, comment, media_id, eigener_name):
    cid = comment["id"]
    if cid in state["team_kommentare"] or cid in state["teams"]:
        return
    if (comment.get("username") or "").lower() == (eigener_name or "").lower():
        return
    # Gründer schreibt einen weiteren Kommentar zu seinem Team ("Wer bei FC X mitspielen will, antwortet hier"):
    # Antworten darunter zählen ebenfalls für das Team.
    autor = (comment.get("username") or "").lower()
    text = comment.get("text") or ""
    for t in aktive_teams(state):
        if (t.get("gruender") or "").lower() == autor and t["name"].lower() in text.lower():
            state["team_kommentare"][cid] = "thread"
            t.setdefault("threads", []).append(cid)
            return
    status, name = parse_team(text)
    if status is None:
        # normaler Kommentar, kein Team: nur ausblenden, wenn er unangebracht ist
        if cid not in state["team_kommentare"] and unangebracht(comment.get("text")):
            state["team_kommentare"][cid] = "ausgeblendet"
            _ausblenden(state, cid)
        return
    if status != "ok":
        state["team_kommentare"][cid] = status
        if status == "ungueltig":
            _antwort(state, cid, "Dein Teamname braucht 3 bis 20 Zeichen (Buchstaben, Zahlen, Leerzeichen). Schreib einfach einen neuen Kommentar, z. B.: TEAM FC Donner", wichtig=True)
        else:
            _ausblenden(state, cid)
        return
    if any(t["name"].lower() == name.lower() for t in aktive_teams(state)):
        state["team_kommentare"][cid] = "vergeben"
        _antwort(state, cid, f"Der Name {name} ist schon vergeben. Bitte wähle einen anderen.", wichtig=True)
        return
    state["team_kommentare"][cid] = "team"
    team = state["teams"][cid] = neues_team(comment, name, media_id)
    gruender_positionen(state, team, comment)
    _antwort(state, cid, f"Dein Team {name} wurde gegründet! Hol deine Freunde dazu und gewinnt die Liga. Viel Erfolg! ⚽ "
                         f"Positionen: {POS_LISTE} – oder FAN.", wichtig=True)


def gruender_positionen(state, team, comment):
    """Positionen im Gründungskommentar: "Team FC X Position: Torwart" / "FC Galaxy @freund ZM? Ich IV"."""
    team["gruender_geprueft"] = True
    text, name, cid = comment.get("text") or "", team["name"], team["id"]
    k = text.lower().find(name.lower())
    rest = text[k + len(name):] if k >= 0 else ""
    eigene, _ = zuordnungen(rest)
    gruender = comment.get("username") or team.get("gruender") or ""
    if eigene and eigene[0] == "pos" and gruender:
        m = {"user": gruender, "reply_id": cid, "ts": comment.get("timestamp") or team["erstellt"], "likes": comment.get("like_count", 0) or 0, "gruender": True}
        platz_vergeben(state, team, gruender, eigene[1], m, None)
    erwaehnte_eintragen(state, team, rest, cid, gruender)


def stadion_pruefen(state, team):
    neu = stufe_fuer_fans(team_fans(team))
    if neu > team["max_stufe"]:
        team["max_stufe"] = neu
        st = stadion(neu)
        _antwort(state, team["id"], f"{team['name']} hat jetzt {team_fans(team)} Fans! Das Stadion wächst auf Stufe {neu}: {st['name']}.")


def antwort_verarbeiten(state, team, reply, eigener_name):
    rid = reply["id"]
    user = reply.get("username") or ""
    if rid in state["verarbeitet"] or user.lower() == (eigener_name or "").lower():
        return
    art, pos = parse_antwort(reply.get("text"))
    if art == "ungueltig" and zuordnungen(re.sub(r"^\s*(?:@[\w.]+[\s,:]*)+", "", reply.get("text") or ""))[1]:
        art = None   # nur Freunde erwähnt, selbst keine Position
    likes = reply.get("like_count", 0) or 0
    mitglied = {"user": user, "reply_id": rid, "ts": reply["timestamp"], "likes": likes}

    if art == "ungueltig":
        state["verarbeitet"][rid] = "ungueltig"
        if unangebracht(reply.get("text")):
            _ausblenden(state, rid)      # nur Unangebrachtes verschwindet, normales Mitreden bleibt sichtbar
        else:
            _antwort(state, team["id"], f"@{user} Bitte antworte nur mit einer Position ({POS_LISTE}) oder mit FAN.")
        return

    if art == "fan":
        anderes = fan_team(state, user)
        if anderes:
            state["verarbeitet"][rid] = "abgelehnt"
            _antwort(state, team["id"], f"@{user} du bist diese Saison schon Fan von {anderes['name']}.")
            return
        state["verarbeitet"][rid] = "fan"
        team["fans_benannt"].append({"user": user, "reply_id": rid, "ts": reply["timestamp"]})
        voll = stadion(team["max_stufe"])["voll"]
        _antwort(state, team["id"], f"@{user} hat jetzt einen Platz im Stadion von {team['name']} ({team_fans(team)}/{voll}).")
        stadion_pruefen(state, team)
        return

    erwaehnte_eintragen(state, team, reply.get("text"), rid, user)
    if art is None:
        state["verarbeitet"][rid] = "erwaehnung"
        return
    # Wurde der User schon von jemandem erwähnt und antwortet jetzt selbst: seine Antwort zählt (Likes)
    for sl in SLOTS:
        for rolle in ("stamm", "aw"):
            m = team["slots"][sl][rolle]
            if m and m.get("erwaehnt") and m["user"].lower() == user.lower():
                m.update({"reply_id": rid, "ts": reply["timestamp"], "likes": likes, "erwaehnt": False})
                state["verarbeitet"][rid] = rolle
                return
    platz_vergeben(state, team, user, pos, mitglied, rid)


# Markierte Freunde ("@freund ZM") werden NICHT automatisch eingetragen: wer mitspielen will, antwortet selbst.
ERWAEHNTE_EINTRAGEN = False


def erwaehnte_eintragen(state, team, text, quelle_id, autor):
    """Erwähnte Freunde ("@freund ZM") bekommen ihre Position; sie hängen am Kommentar, in dem sie erwähnt wurden."""
    if not ERWAEHNTE_EINTRAGEN:
        return
    _, andere = zuordnungen(text)
    for u, pos in andere:
        if u.lower() == (autor or "").lower() or spieler_team(state, u):
            continue
        m = {"user": u, "reply_id": quelle_id, "ts": None, "likes": 0, "erwaehnt": True}
        platz_vergeben(state, team, u, pos, m, None)


def platz_vergeben(state, team, user, pos, mitglied, rid):
    def merke(wert):
        if rid:
            state["verarbeitet"][rid] = wert
    anderes = spieler_team(state, user)
    if anderes:
        merke("abgelehnt")
        _antwort(state, team["id"], f"@{user} du spielst diese Saison schon für {anderes['name']}.")
        return
    for s in slots_fuer(pos):
        if not team["slots"][s]["stamm"]:
            team["slots"][s]["stamm"] = mitglied
            merke("stamm")
            n = stammelf_anzahl(team)
            _antwort(state, team["id"], f"@{user} ist {DE.get(pos, pos)} bei {team['name']} (Startelf {n}/11).")
            if n == 11:
                _antwort(state, team["id"], f"{team['name']} ist komplett (11/11) und spielbereit!")
            return
    for s in slots_fuer(pos):
        if not team["slots"][s]["aw"]:
            team["slots"][s]["aw"] = mitglied
            merke("aw")
            _antwort(state, team["id"], f"@{user}, du bist Ersatz auf {DE.get(pos, pos)} bei {team['name']}.")
            return
    merke("voll")
    frei = ", ".join(DE.get(x, x) for x in freie_positionen(team)) or "keine"
    _antwort(state, team["id"], f"@{user} {DE.get(pos, pos)} ist voll besetzt. Frei: {frei}")


def team_abgleichen(state, team, like_count, replies):
    """Likes aktualisieren, gelöschte Antworten entfernen, AW nachrücken lassen."""
    team["likes"] = like_count or 0
    nach_id = {r["id"]: r for r in replies}
    nach_id[team["id"]] = {"id": team["id"], "like_count": like_count or 0}
    for s in SLOTS:
        slot = team["slots"][s]
        for rolle in ("stamm", "aw"):
            m = slot[rolle]
            if not m:
                continue
            r = nach_id.get(m["reply_id"])
            if r is None:
                slot[rolle] = None
            elif not m.get("erwaehnt"):
                m["likes"] = r.get("like_count", 0) or 0
        if not slot["stamm"] and slot["aw"]:
            slot["stamm"], slot["aw"] = slot["aw"], None
            _antwort(state, team["id"], f"@{slot['stamm']['user']} rückt bei {team['name']} auf {DE.get(slot_pos(s), slot_pos(s))} in die Startelf.")
    team["fans_benannt"] = [f for f in team["fans_benannt"] if f["reply_id"] in nach_id]
    stadion_pruefen(state, team)


# --- Turnier ----------------------------------------------------------------
def aufstellung(team):
    """Pro Slot spielt, wer mehr Likes hat; bei Gleichstand der Stammspieler."""
    out = {}
    for s in SLOTS:
        st, aw = team["slots"][s]["stamm"], team["slots"][s]["aw"]
        if aw and (not st or aw["likes"] > st["likes"]):
            out[s] = ("aw", aw)
        elif st:
            out[s] = ("stamm", st)
        else:
            out[s] = (None, None)
    return out


def staerke(team):
    return sum(punkte(m, team) for _, m in aufstellung(team).values() if m)


def likes_total(team):
    return sum(m["likes"] for _, m in aufstellung(team).values() if m)


def _round_robin(ids):
    ids = list(ids)
    if len(ids) % 2:
        ids.append(None)
    n = len(ids)
    runden = []
    for _ in range(n - 1):
        paare = [(ids[i], ids[n - 1 - i]) for i in range(n // 2)]
        runden.append([p for p in paare if None not in p])
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    return runden


def _tabelle(gruppe_ids, spiele, teams):
    tab = {i: {"team": i, "sp": 0, "s": 0, "u": 0, "n": 0, "tore": 0, "gegen": 0, "pkt": 0} for i in gruppe_ids}
    for sp in spiele:
        h, a = sp["heim"], sp["gast"]
        gh, ga = sp["tore"]
        for x, gx, gy in ((h, gh, ga), (a, ga, gh)):
            r = tab[x]
            r["sp"] += 1
            r["tore"] += gx
            r["gegen"] += gy
            if gx > gy:
                r["s"] += 1
                r["pkt"] += 3
            elif gx == gy:
                r["u"] += 1
                r["pkt"] += 1
            else:
                r["n"] += 1
    zeilen = list(tab.values())
    zeilen.sort(key=lambda r: (-r["pkt"], -(r["tore"] - r["gegen"]), -r["tore"], -team_fans(teams[r["team"]]), teams[r["team"]]["erstellt"]))
    return zeilen


def _ko_sieger(a, b, teams, st):
    ga, gb = ergebnis(st[a], st[b])
    penalty = None
    if ga > gb:
        sieger = a
    elif gb > ga:
        sieger = b
    else:
        ka = (likes_total(teams[a]), team_fans(teams[a]))
        kb = (likes_total(teams[b]), team_fans(teams[b]))
        if ka != kb:
            sieger = a if ka > kb else b
        else:
            sieger = a if teams[a]["erstellt"] <= teams[b]["erstellt"] else b
        penalty = sieger
    return {"heim": a, "gast": b, "tore": [ga, gb], "sieger": sieger, "penalty": penalty}


def _rundenname(spiele):
    return {1: "Finale", 2: "Halbfinale", 4: "Viertelfinale", 8: "Achtelfinale"}.get(spiele, f"Runde der letzten {spiele * 2}")


def turnier_berechnen(teams_dict, seed):
    """teams_dict: id -> team (nur komplette Teams). Gibt das Turnier zurück."""
    ids = sorted(teams_dict, key=lambda i: teams_dict[i]["erstellt"])
    st = {i: staerke(teams_dict[i]) for i in ids}
    turnier = {"staerken": st, "gruppen": [], "playoffs": [], "platz3": None, "top3": [], "meister": None}
    n = len(ids)
    if n < 2:
        return turnier
    rng = random.Random(seed)
    rng.shuffle(ids)

    if n == 2:
        fin = _ko_sieger(ids[0], ids[1], teams_dict, st)
        turnier["playoffs"] = [{"name": "Finale", "spiele": [fin]}]
        verlierer = ids[1] if fin["sieger"] == ids[0] else ids[0]
        turnier["top3"] = [fin["sieger"], verlierer]
        turnier["meister"] = fin["sieger"]
        return turnier

    g = 1 if n <= 5 else math.ceil(n / 4)
    gruppen = [ids[i::g] for i in range(g)]
    qualifiziert_sieger, qualifiziert_zweite = [], []
    for gi, gids in enumerate(gruppen):
        spiele = []
        for runde in _round_robin(gids):
            for h, a in runde:
                spiele.append({"heim": h, "gast": a, "tore": list(ergebnis(st[h], st[a]))})
        tab = _tabelle(gids, spiele, teams_dict)
        turnier["gruppen"].append({"name": "Gruppe " + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[gi], "teams": gids, "spiele": spiele, "tabelle": tab})
        qualifiziert_sieger.append(tab[0])
        qualifiziert_zweite.append(tab[1])

    def rang(r):
        return (-r["pkt"], -(r["tore"] - r["gegen"]), -r["tore"], -team_fans(teams_dict[r["team"]]))

    if g == 1:
        tab = turnier["gruppen"][0]["tabelle"]
        fin = _ko_sieger(tab[0]["team"], tab[1]["team"], teams_dict, st)
        turnier["playoffs"] = [{"name": "Finale", "spiele": [fin]}]
        verlierer = tab[1]["team"] if fin["sieger"] == tab[0]["team"] else tab[0]["team"]
        turnier["top3"] = [fin["sieger"], verlierer, tab[2]["team"]]
        turnier["meister"] = fin["sieger"]
        return turnier

    setzliste = [r["team"] for r in sorted(qualifiziert_sieger, key=rang)] + [r["team"] for r in sorted(qualifiziert_zweite, key=rang)]
    p = 1
    while p < len(setzliste):
        p *= 2
    setz = setzliste + [None] * (p - len(setzliste))
    # Standard-Klammer: 1 gegen p, 2 gegen p-1 ...
    reihenfolge = [1]
    while len(reihenfolge) < p:
        m = len(reihenfolge) * 2
        reihenfolge = [x for r in reihenfolge for x in (r, m + 1 - r)]
    feld = [setz[i - 1] for i in reihenfolge]

    halbfinal_verlierer = []
    while len(feld) > 1:
        spiele, weiter = [], []
        for i in range(0, len(feld), 2):
            a, b = feld[i], feld[i + 1]
            if a is None or b is None:
                weiter.append(a if b is None else b)
                spiele.append({"heim": a or b, "gast": None, "freilos": True, "sieger": a or b})
                continue
            sp = _ko_sieger(a, b, teams_dict, st)
            spiele.append(sp)
            weiter.append(sp["sieger"])
            if len(feld) == 4:
                halbfinal_verlierer.append(b if sp["sieger"] == a else a)
        turnier["playoffs"].append({"name": _rundenname(len(feld) // 2), "spiele": spiele})
        feld = weiter

    fin = turnier["playoffs"][-1]["spiele"][0]
    meister = fin["sieger"]
    zweiter = fin["gast"] if meister == fin["heim"] else fin["heim"]
    dritter = None
    if len(halbfinal_verlierer) == 2:
        sp3 = _ko_sieger(halbfinal_verlierer[0], halbfinal_verlierer[1], teams_dict, st)
        turnier["platz3"] = sp3
        dritter = sp3["sieger"]
    elif len(halbfinal_verlierer) == 1:
        dritter = halbfinal_verlierer[0]
    turnier["meister"] = meister
    turnier["top3"] = [x for x in (meister, zweiter, dritter) if x]
    return turnier


# --- Saisonwechsel ----------------------------------------------------------
def saison_abschliessen(state):
    s = state["saison"]
    t = state["turnier"]
    top3 = (t or {}).get("top3", [])
    if s:
        state["archiv"].append({
            "nr": s["nr"],
            "ende": s["ende"],
            "teams": len([x for x in aktive_teams(state) if ist_komplett(x)]),
            "top3": [state["teams"][i]["name"] for i in top3 if i in state["teams"]],
            "meister": state["teams"][t["meister"]]["name"] if t and t.get("meister") in state["teams"] else None,
        })
    neue_teams = {}
    for i in top3:
        team = state["teams"].get(i)
        if team:
            team["behalten"] = team.get("behalten", 0) + 1
            neue_teams[i] = team
    state["teams"] = neue_teams
    state["turnier"] = None
    state["shoutout"] = False
    state["saison"] = None
