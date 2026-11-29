"""Entscheidet, ob der Bot jetzt laufen soll: um 0:00 und 12:00 Uhr Zürcher Zeit.

Gibt "laufen=ja" oder "laufen=nein" aus (für GitHub Actions). Gelaufen wird, wenn seit dem
letzten Zeitfenster (0:00 oder 12:00) noch kein Lauf stattgefunden hat. Von Hand gestartete
Läufe (workflow_dispatch) laufen immer.
"""
import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Zurich")


def letztes_fenster(jetzt):
    return jetzt.replace(hour=12 if jetzt.hour >= 12 else 0, minute=0, second=0, microsecond=0)


def soll_laufen(jetzt, letzter_lauf):
    if letzter_lauf is None:
        return True
    return letzter_lauf < letztes_fenster(jetzt)


if __name__ == "__main__":
    jetzt = datetime.now(TZ)
    pfad = Path(__file__).resolve().parent.parent / "data" / "state.json"
    letzter = None
    try:
        wert = json.loads(pfad.read_text()).get("letzter_lauf")
        letzter = datetime.fromisoformat(wert).astimezone(TZ) if wert else None
    except (OSError, ValueError):
        pass
    ja = os.environ.get("EVENT") == "workflow_dispatch" or soll_laufen(jetzt, letzter)
    print("laufen=" + ("ja" if ja else "nein"))
