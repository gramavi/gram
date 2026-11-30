"""Gramleagues-Bot: ein Durchlauf.

Wird von GitHub Actions alle 15 Minuten gestartet:
  1. Saisonwechsel prüfen (Sonntag 23:59)
  2. Saison-Post finden (neuester Post mit #gramleagues in der Beschreibung)
  3. Team-Kommentare und Antworten lesen, Positionen/Fans vergeben, Likes zählen
  4. Nach Anmeldeschluss (Samstag 23:59) das Turnier berechnen
  5. Antworten auf Instagram senden
  6. docs/data/league.json für die Website schreiben
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liga  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE_DATEI = ROOT / "data" / "state.json"
LEAGUE_DATEI = ROOT / "docs" / "data" / "league.json"
HASHTAG = "#gramleagues"
MAX_AKTIONEN = 40
MAX_POSTS = 25


def p(t):
    return liga.parse_zeit(t)


def saison_post_finden(api, fenster, ausser=None):
    frueheste = p(fenster["start"]) - timedelta(hours=6)
    kandidaten = [m for m in api.medien() if HASHTAG in (m.get("caption") or "").lower() and p(m["timestamp"]) >= frueheste and m["id"] != ausser]
    kandidaten.sort(key=lambda m: p(m["timestamp"]))
    return kandidaten[0] if kandidaten else None


def synchronisieren(api, state, eigener_name):
    s = state["saison"]
    schluss = p(s["anmeldeschluss"])

    # Gespielt wird unter allen Beiträgen: die neuesten MAX_POSTS Posts und Reels werden gelesen,
    # gezählt werden Kommentare aus der Anmeldephase dieser Saison.
    start = p(s.get("anmeldung_ab") or s["start"])
    medien = [m for m in api.medien()[:MAX_POSTS] if p(m["timestamp"]) < schluss]
    if s.get("media_id") and s["media_id"] not in [m["id"] for m in medien] and api.medium(s["media_id"]):
        medien.append({"id": s["media_id"]})
    kommentare = []
    for m in medien:
        for c in api.kommentare(m["id"]):
            if start <= p(c["timestamp"]) < schluss:
                kommentare.append((p(c["timestamp"]), c["id"], c, m["id"]))
    kommentare.sort(key=lambda x: (x[0], x[1]))
    for _, _, c, media_id in kommentare:
        liga.team_kommentar_verarbeiten(state, c, media_id, eigener_name)

    neu = []
    for team in liga.aktive_teams(state):
        info = api.kommentar(team["id"])
        if info is None:
            team["aufgeloest"] = True
            continue
        if not team.get("gruender_geprueft"):   # ältere Teams: Positionen aus dem Gründungskommentar nachtragen
            liga.gruender_positionen(state, team, info)
        antworten = api.antworten(team["id"])
        for th in list(team.get("threads", [])):   # weitere Kommentare des Gründers zu seinem Team
            antworten += api.antworten(th)
        liga.team_abgleichen(state, team, info.get("like_count", 0), antworten)
        for r in antworten:
            # unverständliche Antworten werden bei jedem Lauf neu geprüft (der Bot lernt dazu)
            if state["verarbeitet"].get(r["id"]) in ("ungueltig", "erwaehnung"):
                del state["verarbeitet"][r["id"]]
            if r["id"] not in state["verarbeitet"] and p(r["timestamp"]) < schluss:
                neu.append((p(r["timestamp"]), team["id"], r))
    neu.sort(key=lambda x: (x[0], x[2]["id"]))
    for _, team_id, r in neu:
        team = state["teams"][team_id]
        if not team.get("aufgeloest"):
            liga.antwort_verarbeiten(state, team, r, eigener_name)


def shoutout_text(state):
    t = state["turnier"]
    team = state["teams"][t["meister"]]
    spieler = []
    for slot in liga.SLOTS:
        rolle, m = liga.aufstellung(team)[slot]
        if m:
            spieler.append("@" + m["user"])
    return (f"Shoutout an {team['name']}, Meister der Gramleagues Saison {state['saison']['nr']}! "
            f"Gratulation {' '.join(spieler)}")


def medien_neuester(api):
    m = api.medien()
    return m[0]["id"] if m else None


def saison_starten(api, state, fenster, nr=None):
    if nr is None:
        nr = state["archiv"][-1]["nr"] + 1 if state["archiv"] else 1
    media = saison_post_finden(api, fenster)
    state["saison"] = {"nr": nr, "media_id": media["id"] if media else None, "permalink": media.get("permalink") if media else None, **fenster}


def lauf(api, state, now, eigener_name):
    if state["saison"] and now >= p(state["saison"]["ende"]):
        liga.saison_abschliessen(state)

    if not state["saison"]:
        # Eine Saison startet automatisch jeden Monat. Ein Post mit #gramleagues ist optional (wird verlinkt).
        saison_starten(api, state, liga.saison_fenster(now))

    s = state["saison"]
    if s and not s.get("media_id"):
        media = saison_post_finden(api, s)
        if media:
            s["media_id"], s["permalink"] = media["id"], media.get("permalink")
    if s and s.get("media_id") and state["turnier"] is None and api.medium(s["media_id"]) is None:
        # Der Saison-Post wurde gelöscht: auf den nächsten Post mit dem Hashtag in diesem Monat wechseln.
        # Teams, deren Kommentare mit dem alten Post verschwunden sind, lösen sich beim Abgleich von selbst auf.
        neu = saison_post_finden(api, s, ausser=s["media_id"])
        if neu:
            print("Season post was deleted, switching to", neu["id"])
            s["media_id"], s["permalink"] = neu["id"], neu.get("permalink")
        else:
            print("Season post was deleted; still reading all other posts.")
            s["media_id"], s["permalink"] = None, None
    if s and now >= p(s["anmeldeschluss"]) and now < p(s["ende"]) and not liga.aktive_teams(state):
        # Niemand hat sich angemeldet: kein leeres Turnier, sondern direkt die Anmeldung für den nächsten Monat öffnen.
        print("No teams this season; opening sign-up for next month now.")
        state["turnier"], state["shoutout"], state["saison"] = None, False, None
        saison_starten(api, state, liga.saison_fenster(now, naechster=True), nr=s["nr"])
        # Neustart: Kommentare aus der leeren Saison zählen weiter mit
        state["saison"]["anmeldung_ab"] = s.get("anmeldung_ab") or s["start"]
        s = state["saison"]
    if s and state["turnier"] is None:
        synchronisieren(api, state, eigener_name)
        if now >= p(s["anmeldeschluss"]):
            komplett = {i: t for i, t in state["teams"].items() if not t.get("aufgeloest") and liga.ist_komplett(t)}
            state["turnier"] = liga.turnier_berechnen(komplett, seed=f"{s['nr']}-{s['media_id']}")
            state["turnier"]["berechnet"] = liga.iso(now)

    if s and state["turnier"] and not state["shoutout"] and now >= p(s["reveal"]["final"]):
        if state["turnier"].get("meister") and (s.get("media_id") or medien_neuester(api)):
            state["aktionen"].append({"typ": "media_kommentar", "media_id": s.get("media_id") or medien_neuester(api), "text": shoutout_text(state)})
        state["shoutout"] = True

    aktionen_ausfuehren(api, state)


# Der Bot antwortet nur auf Instagram, wenn die Repository-Variable BOT_ANTWORTEN auf "an" steht.
# Sonst liest er die Kommentare nur aus und führt die Liga.
ANTWORTEN_AN = os.environ.get("BOT_ANTWORTEN", "aus").strip().lower() in ("an", "on", "true", "1")
# Unangebrachte Kommentare blendet er trotzdem aus (Variable BOT_AUSBLENDEN = "aus" schaltet das ab).
AUSBLENDEN_AN = os.environ.get("BOT_AUSBLENDEN", "an").strip().lower() in ("an", "on", "true", "1", "")


def aktionen_ausfuehren(api, state):
    if not ANTWORTEN_AN:
        erlaubt = [a for a in state["aktionen"] if (a["typ"] == "ausblenden" and AUSBLENDEN_AN) or (a["typ"] == "antwort" and a.get("wichtig"))]
        weg = len(state["aktionen"]) - len(erlaubt)
        if weg:
            print("Replies are switched off:", weg, "pending replies dropped.")
        state["aktionen"] = erlaubt
    offen = state["aktionen"]
    jetzt, spaeter = offen[:MAX_AKTIONEN], offen[MAX_AKTIONEN:]
    for a in jetzt:
        try:
            if a["typ"] == "antwort":
                api.antworten_senden(a["comment_id"], a["text"])
            elif a["typ"] == "ausblenden":
                api.ausblenden(a["comment_id"])
            elif a["typ"] == "media_kommentar":
                api.media_kommentar(a["media_id"], a["text"])
        except Exception as e:  # eine fehlgeschlagene Antwort darf den Lauf nicht stoppen
            print("Aktion fehlgeschlagen:", a, e, file=sys.stderr)
    state["aktionen"] = spaeter


def _mitglied(m, t):
    if not m:
        return None
    return {"user": m["user"], "likes": m["likes"], "level": liga.level(m["likes"]), "punkte": liga.punkte(m, t)}


def export(state, now):
    s = state["saison"]
    teams = []
    for t in liga.aktive_teams(state):
        auf = liga.aufstellung(t)
        slots = []
        for sl in liga.SLOTS:
            st, aw = t["slots"][sl]["stamm"], t["slots"][sl]["aw"]
            slots.append({"slot": sl, "pos": liga.slot_pos(sl), "stamm": _mitglied(st, t), "aw": _mitglied(aw, t), "spielt": auf[sl][0]})
        stadion = liga.stadion(t["max_stufe"])
        teams.append({
            "id": t["id"], "name": t["name"], "gruender": t["gruender"], "erstellt": t["erstellt"],
            "fans": liga.team_fans(t), "fans_anonym": t["likes"],
            "fans_benannt": [f["user"] for f in sorted(t["fans_benannt"], key=lambda f: f["ts"])],
            "stufe": t["max_stufe"], "stadion": stadion["name"], "kapazitaet": stadion["voll"],
            "stammelf": liga.stammelf_anzahl(t), "komplett": liga.ist_komplett(t),
            "staerke": liga.staerke(t), "likes_total": liga.likes_total(t), "bonus": liga.bonus(t),
            "behalten": t.get("behalten", 0), "slots": slots,
        })
    if not s:
        status = "warten"
    elif now < p(s["anmeldeschluss"]):
        status = "anmeldung"
    else:
        status = "turnier"
    saison = None
    if s:
        saison = {k: s[k] for k in ("nr", "permalink", "start", "anmeldeschluss", "ende", "reveal")}
    return {
        "stand": liga.iso(now),
        "status": status,
        "saison": saison,
        "naechste_saison": None if s else liga.saison_fenster(now),
        "stadien": liga.STADIEN,
        "level": [{"ab": 0, "level": 0}] + [{"ab": a, "level": l} for a, l in liga.LEVEL_SCHWELLEN],
        "bonus_pro_stufe": liga.BONUS_PRO_STUFE,
        "teams": teams,
        "turnier": state["turnier"],
        "archiv": state["archiv"],
    }


def laden():
    if STATE_DATEI.exists():
        return json.loads(STATE_DATEI.read_text())
    return liga.neuer_zustand()


def speichern(state, now, state_datei=STATE_DATEI, league_datei=LEAGUE_DATEI):
    state_datei.parent.mkdir(parents=True, exist_ok=True)
    league_datei.parent.mkdir(parents=True, exist_ok=True)
    state_datei.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    league_datei.write_text(json.dumps(export(state, now), ensure_ascii=False, indent=1))


def main():
    from instagram import InstagramAPI

    token = os.environ.get("IG_TOKEN")
    user_id = os.environ.get("IG_USER_ID")
    eigener_name = os.environ.get("IG_USERNAME", "")
    if not token or not user_id:
        print("IG_TOKEN and IG_USER_ID are missing (GitHub secrets).", file=sys.stderr)
        sys.exit(1)
    api = InstagramAPI(token, user_id)
    konto = api.konto()
    print("Connected to Instagram account:", konto.get("username"), "via", api.base.split("/")[2])
    state = laden()
    now = datetime.now(timezone.utc)
    lauf(api, state, now, eigener_name)
    state["letzter_lauf"] = liga.iso(now)
    speichern(state, now)
    print("OK", liga.iso(now), "Teams:", len(liga.aktive_teams(state)))


if __name__ == "__main__":
    main()
