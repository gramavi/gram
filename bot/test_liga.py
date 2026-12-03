"""Tests: python3 bot/test_liga.py"""
import os
os.environ.setdefault("BOT_ANTWORTEN", "an")  # Tests prüfen auch das Antworten
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liga  # noqa: E402
import run  # noqa: E402
from fake_instagram import FakeAPI  # noqa: E402

TZ = liga.TZ


def t(*a):
    return datetime(*a, tzinfo=TZ)


def test_fenster():
    f = liga.saison_fenster(t(2026, 11, 11, 15, 0))
    assert f["start"].startswith("2026-11-01T00:00"), f
    assert f["anmeldeschluss"].startswith("2026-11-29T23:59")
    assert f["reveal"]["final"].startswith("2026-11-30T20:00")
    assert f["ende"].startswith("2026-11-30T23:59")
    assert liga.saison_fenster(t(2026, 11, 30, 23, 59, 30))["start"].startswith("2026-12-01T00:00")
    d = liga.saison_fenster(t(2026, 12, 5, 9, 0))
    assert d["anmeldeschluss"].startswith("2026-12-30T23:59") and d["ende"].startswith("2026-12-31T23:59")
    assert liga.saison_fenster(t(2027, 2, 10, 9, 0))["anmeldeschluss"].startswith("2027-02-27T23:59")
    assert liga.saison_fenster(t(2026, 12, 31, 23, 59, 30))["start"].startswith("2027-01-01T00:00")


def test_parser():
    assert liga.parse_antwort("@some.player ZM") == ("pos", "CM")
    assert liga.parse_antwort("  cm ") == ("pos", "CM")
    assert liga.parse_antwort("zm") == ("pos", "CM") and liga.parse_antwort("TW") == ("pos", "GK")
    assert liga.parse_antwort("fan") == ("fan", None)
    assert liga.parse_antwort("Stürmer bitte") == ("pos", "ST")  # Freitext wird jetzt verstanden
    assert liga.parse_antwort("Hallo!")[0] == "ungueltig"
    assert liga.parse_team("TEAM FC Bergblitz") == ("ok", "FC Bergblitz")
    assert liga.parse_team("team   Los  Adlers ") == ("ok", "Los Adlers")
    assert liga.parse_team("TEAM ab")[0] == "ungueltig"
    assert liga.parse_team("Hallo zusammen") == (None, None)


def test_werte():
    assert [liga.level(x) for x in (0, 1, 2, 4, 5, 99, 100, 499, 500, 5000)] == [0, 0, 1, 1, 2, 8, 9, 19, 20, 20]
    assert [liga.stufe_fuer_fans(x) for x in (0, 99, 100, 249, 250, 499, 500, 999, 1000, 3000)] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    assert liga.ergebnis(30, 30) == (1, 1)
    assert liga.ergebnis(40, 30) == (1, 0)
    assert liga.ergebnis(60, 40) == (2, 1)
    assert liga.ergebnis(20, 60) == (0, 2)
    assert liga.ergebnis(100, 40) == (3, 0)
    t = liga.neues_team({"id": "x", "username": "u", "timestamp": "2026-11-10T10:00:00+00:00"}, "Bonus FC", "m")
    t["max_stufe"] = 5
    assert liga.bonus(t) == 5 and liga.punkte({"likes": 500}, t) == 25 and liga.punkte({"likes": 0}, t) == 5


def _team_voll(api, media, name, ts, prefix, likes=lambda: 10):
    tid = api.kommentieren(media, prefix + "_boss", "TEAM " + name, ts, likes=30)
    i = 0
    for pos, n in liga.POSITIONEN.items():
        for _ in range(n):
            i += 1
            api.antworten_auf(tid, f"{prefix}_{i}", f"@{prefix}_boss {pos}", ts + timedelta(minutes=i), likes())
    return tid


def test_ablauf():
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    mo = t(2026, 11, 9, 10, 0)
    api.now = mo
    media = api.post("Saison 1 #Gramleagues", mo)["id"]
    a = _team_voll(api, media, "FC Bergblitz", mo + timedelta(hours=1), "a")
    api.kommentieren(media, "x", "TEAM fc bergblitz", mo + timedelta(hours=2))  # Name vergeben
    api.now = mo + timedelta(hours=3)
    run.lauf(api, state, api.now, "gramleagues")
    team = state["teams"][a]
    assert liga.ist_komplett(team)
    assert len([x for x in state["teams"].values()]) == 1
    # AW, doppelt, ungültig, Fan
    aw = api.antworten_auf(a, "a_aw", "ST", mo + timedelta(hours=4), likes=99)
    api.antworten_auf(a, "a_aw", "CM", mo + timedelta(hours=4, minutes=1))
    api.antworten_auf(a, "a_aw2", "ST", mo + timedelta(hours=4, minutes=2))
    bad = api.antworten_auf(a, "spam", "Hallo!", mo + timedelta(hours=4, minutes=3))
    boese = api.antworten_auf(a, "troll", "du wichser", mo + timedelta(hours=4, minutes=4))
    frech = api.kommentieren(media, "troll2", "what a shit page", mo + timedelta(hours=4, minutes=5))
    api.antworten_auf(a, "fan1", "FAN", mo + timedelta(hours=4, minutes=4))
    api.now = mo + timedelta(hours=5)
    run.lauf(api, state, api.now, "gramleagues")
    assert team["slots"]["ST"]["aw"]["user"] == "a_aw"
    assert state["verarbeitet"][bad] == "ungueltig" and bad not in api.versteckt   # normales Mitreden bleibt sichtbar
    assert boese in api.versteckt and frech in api.versteckt
    assert team["fans_benannt"][0]["user"] == "fan1"
    assert liga.team_fans(team) == 31  # 30 Likes + 1 Fan
    assert liga.aufstellung(team)["ST"][0] == "aw"  # 99 Likes > 10
    # Stammspieler löscht Antwort -> AW rückt nach
    st_id = team["slots"]["ST"]["stamm"]["reply_id"]
    api.loeschen(st_id)
    api.liken(a, 120)  # 120 Likes + 1 Fan -> Stufe 2
    api.now = mo + timedelta(hours=6)
    run.lauf(api, state, api.now, "gramleagues")
    assert team["slots"]["ST"]["stamm"]["reply_id"] == aw and team["slots"]["ST"]["aw"] is None
    assert team["max_stufe"] == 2
    texte = [x[2] for x in api.gesendet if x[0] == "antwort"]
    assert any("schon vergeben" in x for x in texte)
    assert any("schon für FC Bergblitz" in x for x in texte)
    assert any("wächst auf Stufe 2: Sportplatz" in x for x in texte)

    # Weitere Teams, Turnier, Saisonwechsel
    ids = [a]
    for k in range(1, 8):
        ids.append(_team_voll(api, media, f"Team {k}", mo + timedelta(days=1, hours=k), f"t{k}", likes=lambda: random.randint(0, 300)))
    spaet = api.kommentieren(media, "spaet", "TEAM Zu Spaet", t(2026, 11, 30, 1, 0))
    api.now = t(2026, 11, 30, 0, 10)
    run.lauf(api, state, api.now, "gramleagues")
    tu = state["turnier"]
    assert tu and tu["meister"] and len(tu["top3"]) == 3 and len(set(tu["top3"])) == 3
    assert spaet not in state["teams"]
    assert len(tu["gruppen"]) == 2
    for minuten in (5, 20, 35, 50):
        api.now = t(2026, 11, 30, 20, minuten)
        run.lauf(api, state, api.now, "gramleagues")
    assert state["shoutout"] and any(x[0] == "media" for x in api.gesendet)
    top3 = list(tu["top3"])
    api.now = t(2026, 12, 1, 9, 0)
    api.post("Saison 2 #gramleagues", t(2026, 12, 1, 0, 5))
    run.lauf(api, state, api.now, "gramleagues")
    assert state["saison"]["nr"] == 2
    assert set(state["teams"]) == set(top3) | {spaet}  # Kommentar vom Turniertag zählt für die neue Saison
    assert state["archiv"][0]["meister"]
    run.export(state, api.now)


def test_turniergroessen():
    for n in range(0, 25):
        teams = {}
        for i in range(n):
            tm = liga.neues_team({"id": f"t{i}", "username": "x", "timestamp": f"2026-11-1{i % 9}T10:00:00+00:00"}, f"Team {i}", "m")
            for k, s in enumerate(liga.SLOTS):
                tm["slots"][s]["stamm"] = {"user": f"u{i}_{k}", "reply_id": f"r{i}_{k}", "ts": "x", "likes": (i * 37 + k * 11) % 600}
            teams[tm["id"]] = tm
        tu = liga.turnier_berechnen(teams, seed=n)
        if n >= 2:
            assert tu["meister"] in teams
            assert len(set(tu["top3"])) == len(tu["top3"]) == min(3, n)
        else:
            assert tu["meister"] is None



def test_saison_post_geloescht():
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    t = datetime(2026, 11, 3, 12, 0, tzinfo=liga.TZ)
    alt = api.post("Season 1 #gramleagues", t)
    c = api.kommentieren(alt["id"], "user-a", "TEAM Alte Truppe", t)
    run.lauf(api, state, t, "gramleagues")
    assert state["saison"]["media_id"] == alt["id"] and len(state["teams"]) == 1
    # Post samt Kommentaren gelöscht, neuer Post auf Deutsch
    alt["geloescht"] = True
    api.loeschen(c)
    t2 = datetime(2026, 11, 5, 12, 0, tzinfo=liga.TZ)
    neu = api.post("Saison 1 #gramleagues", t2)
    api.kommentieren(neu["id"], "user-b", "team Neue Truppe", t2)
    run.lauf(api, state, t2, "gramleagues")
    assert state["saison"]["media_id"] == neu["id"]
    # Mitspielen unter einem beliebigen Reel
    reel = api.post("Neues Reel", t2 + timedelta(hours=1))
    api.kommentieren(reel["id"], "user-c", "TEAM Reel Kickers", t2 + timedelta(hours=2))
    alt_kommentar = api.kommentieren(reel["id"], "user-d", "TEAM Zu Frueh", datetime(2026, 10, 20, 12, 0, tzinfo=liga.TZ))
    run.lauf(api, state, t2 + timedelta(hours=3), "gramleagues")
    aktiv2 = sorted(x["name"] for x in liga.aktive_teams(state))
    assert aktiv2 == ["Neue Truppe", "Reel Kickers"], aktiv2

if __name__ == "__main__":
    random.seed(1)
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("All tests passed.")


def test_fluegel_kuerzel():
    for text, pos in [("LF", "LW"), ("rf", "RW"), ("LA", "LW"), ("RW", "RW")]:
        assert liga.parse_antwort(text) == ("pos", pos)


def test_team_namen_tolerant():
    assert liga.parse_team("TEAM FC Basel 🔥 wer macht mit?") == ("ok", "FC Basel")
    assert liga.parse_team("Team: Nordstern 04") == ("ok", "Nordstern 04")
    assert liga.parse_team("@gramleagues team Rheinwelle!") == ("ok", "Rheinwelle")
    assert liga.parse_team("team Sturmfront\nwer will Stürmer sein?") == ("ok", "Sturmfront")
    assert liga.parse_team("Teamwork ist alles")[0] is None
    assert liga.parse_team("Coole Idee")[0] is None
    assert liga.parse_team("Team FC Galaxy wir suchen noch einen Torwart") == ("ok", "FC Galaxy")
    assert liga.parse_team('Team "FC Galaxy" wer ist dabei') == ("ok", "FC Galaxy")
    assert liga.parse_team("Teamname: FC Galaxy") == ("ok", "FC Galaxy")
    assert liga.parse_team("Team Name: FC Galaxy") == ("ok", "FC Galaxy")
    assert liga.parse_team("Team FC Schwarzwaldbären Chef:Maximilianmeier.  Torwart: Niklaus") == ("ok", "FC Schwarzwaldbären")
    assert liga.parse_team("Team FC Galaxy Zürich Nord West") == ("ok", "FC Galaxy Zürich")
    assert liga.parse_team("Team FC Basel: wir suchen Spieler") == ("ok", "FC Basel")
    assert liga.parse_team("Fc Niedersachsen ich spiele als stürmer") == ("ok", "FC Niedersachsen")
    assert liga.parse_team("TEAM TSV Gruiten Position: Torwart") == ("ok", "TSV Gruiten")
    assert liga.parse_team("Team TSV Gruiten Position") == ("ok", "TSV Gruiten")
    assert liga.parse_team("Team FC Sturm") == ("ok", "FC Sturm")
    assert liga.parse_team("FC Basel ist mein Lieblingsverein")[0] is None
    assert liga.parse_team("ESV München Freimann") == ("ok", "ESV München Freimann")
    # Vereinsnamen ohne TEAM
    assert liga.parse_team("FC Galaxy") == ("ok", "FC Galaxy")
    assert liga.parse_team("FC Galaxy 🔥🔥") == ("ok", "FC Galaxy")
    assert liga.parse_team("Galaxy FC!") == ("ok", "Galaxy FC")
    assert liga.parse_team("Nordstern United") == ("ok", "Nordstern United")
    assert liga.parse_team("Real Nordstern") == ("ok", "Real Nordstern")
    assert liga.parse_team("FC Basel ist mein Lieblingsverein")[0] is None
    assert liga.parse_team("Fc basel 🔥 wer macht mit")[0] is None
    assert liga.parse_team("Geile Idee 🔥")[0] is None
    assert liga.parse_team("Inter")[0] is None
    assert liga.parse_team("FC Galaxy @amef.11 ZM? Ich IV") == ("ok", "FC Galaxy")
    assert liga.parse_team("FC Basel ist toll!")[0] is None


def test_leere_saison_oeffnet_naechsten_monat():
    from datetime import datetime
    tz = liga.TZ
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    post = api.post("Reel ohne Hashtag", datetime(2026, 11, 20, 12, tzinfo=tz))["id"]
    run.lauf(api, state, datetime(2026, 11, 25, 12, tzinfo=tz), "gramleagues")
    assert state["saison"]["nr"] == 1 and state["saison"]["media_id"] is None  # Saison startet auch ohne #gramleagues
    # Am Turniertag (nach Anmeldeschluss) kommt ein Team-Kommentar, November hat keine Teams
    c = api.kommentieren(post, "anna-x", "TEAM FC Morgen 🔥", datetime(2026, 11, 30, 7, 22, tzinfo=tz))
    run.lauf(api, state, datetime(2026, 11, 30, 7, 30, tzinfo=tz), "gramleagues")
    assert state["saison"]["start"].startswith("2026-12-01") and state["turnier"] is None
    assert state["teams"][c]["name"] == "FC Morgen"
    assert state["saison"]["anmeldung_ab"] < "2026-11-01"  # Kommentare aus dem leeren November zählen weiter
    assert any("Dein Team FC Morgen wurde gegründet" in str(x) for x in api.gesendet)


def test_bestaetigung_auch_wenn_antworten_aus(monkeypatch):
    from datetime import datetime
    tz = liga.TZ
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    post = api.post("Reel", datetime(2026, 12, 2, 12, tzinfo=tz))["id"]
    api.kommentieren(post, "anna-x", "TEAM FC Morgen", datetime(2026, 12, 3, 9, tzinfo=tz))
    monkeypatch.setattr(run, "ANTWORTEN_AN", False)
    run.lauf(api, state, datetime(2026, 12, 3, 9, 15, tzinfo=tz), "gramleagues")
    assert any("Dein Team FC Morgen wurde gegründet" in str(x) for x in api.gesendet)
    # normale Antworten (z. B. Positionsbestätigung) bleiben aus
    team = next(iter(state["teams"]))
    api.kommentieren(post, "ben-y", "ST", datetime(2026, 12, 3, 9, 20, tzinfo=tz), parent=team)
    n = len(api.gesendet)
    run.lauf(api, state, datetime(2026, 12, 3, 9, 30, tzinfo=tz), "gramleagues")
    assert len(api.gesendet) == n


def test_antworten_mit_erwaehnung_vorne():
    assert liga.parse_antwort("@leon_lkhl Sturm") == ("pos", "ST")
    assert liga.parse_antwort("@warneckelinus Linker Flügel") == ("pos", "LW")
    assert liga.parse_antwort("@mxx_br77 Bester Rechtsflügel Deutschlands (wer ist julius)") == ("pos", "RW")


def test_zuordnungen():
    assert liga.zuordnungen("FC Galaxy @amef.11 ZM? Ich IV") == (("pos", "CB"), [("amef.11", "CM")])
    assert liga.zuordnungen("Name:Profispieler.  Psition: Torwart") == (("pos", "GK"), [])
    assert liga.zuordnungen("Ich spiele Stürmer") == (("pos", "ST"), [])
    assert liga.zuordnungen("linker Flügel bitte") == (("pos", "LW"), [])
    assert liga.zuordnungen("@a.b TW @c_d ST") == (None, [("a.b", "GK"), ("c_d", "ST")])
    assert liga.zuordnungen("Bin Fan!") == (("fan", None), [])
    assert liga.zuordnungen("Coole Sache") == (None, [])


def test_positionen_im_gruendungskommentar():
    from datetime import datetime
    tz = liga.TZ
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    post = api.post("Reel", datetime(2026, 12, 2, 12, tzinfo=tz))["id"]
    a = api.kommentieren(post, "sandi", "Team FC Badenwürttemberg Name:Profispieler.  Psition: Torwart", datetime(2026, 12, 3, 9, tzinfo=tz), likes=7)
    b = api.kommentieren(post, "fpro", "FC Galaxy @amef.11 ZM? Ich IV", datetime(2026, 12, 3, 9, 5, tzinfo=tz))
    run.lauf(api, state, datetime(2026, 12, 3, 9, 15, tzinfo=tz), "gramleagues")
    ta, tb = state["teams"][a], state["teams"][b]
    assert ta["slots"]["GK"]["stamm"]["user"] == "sandi" and ta["slots"]["GK"]["stamm"]["likes"] == 7
    assert tb["slots"]["CB1"]["stamm"]["user"] == "fpro"
    assert tb["slots"]["CM1"]["stamm"] is None   # markierter Freund muss selbst antworten
    # amef.11 antwortet selbst -> jetzt ist er dabei
    r = api.kommentieren(post, "amef.11", "ZM", datetime(2026, 12, 3, 10, tzinfo=tz), likes=12, parent=b)
    run.lauf(api, state, datetime(2026, 12, 3, 10, 15, tzinfo=tz), "gramleagues")
    run.lauf(api, state, datetime(2026, 12, 3, 10, 30, tzinfo=tz), "gramleagues")
    m = tb["slots"]["CM1"]["stamm"]
    assert m["user"] == "amef.11" and m["reply_id"] == r and m["likes"] == 12
    assert sum(1 for s in liga.SLOTS for ro in ("stamm", "aw") if tb["slots"][s][ro] and tb["slots"][s][ro]["user"] == "amef.11") == 1
    # Freitext-Antwort und Erwähnung in einer Antwort
    api.kommentieren(post, "lena", "Ich will Stürmer sein! @nico.r TW", datetime(2026, 12, 3, 11, tzinfo=tz), parent=a)
    run.lauf(api, state, datetime(2026, 12, 3, 11, 15, tzinfo=tz), "gramleagues")
    assert ta["slots"]["ST"]["stamm"]["user"] == "lena"
    assert ta["slots"]["GK"]["aw"] is None
    # Gründer löscht Kommentar -> Team weg


def test_weiterer_kommentar_des_gruenders():
    from datetime import datetime
    tz = liga.TZ
    api = FakeAPI("gramleagues")
    state = liga.neuer_zustand()
    post = api.post("Reel", datetime(2026, 12, 2, 12, tzinfo=tz))["id"]
    a = api.kommentieren(post, "sandi", "Team FC Badenwürttemberg Position: Torwart", datetime(2026, 12, 3, 9, tzinfo=tz))
    th = api.kommentieren(post, "sandi", "Wer bei FC Badenwürttemberg mitspielen will soll hier drunter antworten ich spiele als tw", datetime(2026, 12, 3, 9, 5, tzinfo=tz))
    theo = api.kommentieren(post, "theo", "Fc Niedersachsen ich spiele als stürmer", datetime(2026, 12, 3, 9, 6, tzinfo=tz))
    run.lauf(api, state, datetime(2026, 12, 3, 9, 15, tzinfo=tz), "gramleagues")
    assert th not in state["teams"] and state["teams"][a]["threads"] == [th]
    assert state["teams"][theo]["name"] == "FC Niedersachsen" and state["teams"][theo]["slots"]["ST"]["stamm"]["user"] == "theo"
    api.kommentieren(post, "kim", "IV", datetime(2026, 12, 3, 10, tzinfo=tz), parent=th)
    run.lauf(api, state, datetime(2026, 12, 3, 10, 15, tzinfo=tz), "gramleagues")
    run.lauf(api, state, datetime(2026, 12, 3, 10, 30, tzinfo=tz), "gramleagues")
    assert state["teams"][a]["slots"]["CB1"]["stamm"]["user"] == "kim"
