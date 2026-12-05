#!/usr/bin/env python3
"""יוצר נתוני דוגמה (קבוצות בדויות) כדי שאפשר יהיה לראות את האפליקציה לפני חיבור מקור אמיתי."""
import json, random
from datetime import date, timedelta
from pathlib import Path
random.seed(7)
OUT = Path(__file__).parent.parent / "docs" / "data" / "matches.json"
CLUBS = ["הפועל אלף", "מכבי בית", "בית״ר גימל", "עירוני דלת", "אס הא", "הפועל וו", "מכבי זין", "עירוני חית"]
LEAGUES = [("ליגת ילדים א׳ דוגמה", "ילדים א", 2013), ("ליגת ילדים ב׳ דוגמה", "ילדים ב", 2014),
           ("ליגת נערים ג׳ דוגמה", "נערים ג", 2012)]
TODAY = date(2026, 12, 5)
def rr(teams):
    t = teams[:]; n = len(t); rounds = []
    for _ in range(n - 1):
        rounds.append([(t[i], t[n - 1 - i]) for i in range(n // 2)])
        t = [t[0]] + [t[-1]] + t[1:-1]
    return rounds
ms = []
for li, (league, label, year) in enumerate(LEAGUES):
    teams = CLUBS[li:] + CLUBS[:li]
    for r, pairs in enumerate(rr(teams) * 2, 1):
        d = date(2026, 10, 3) + timedelta(weeks=r - 1)
        for k, (h, a) in enumerate(pairs):
            if r % 2 == 0: h, a = a, h
            played = d < TODAY
            ms.append({"league": league, "ageGroup": label, "birthYear": year, "round": r,
                       "date": d.isoformat(), "time": ["09:00", "10:30", "12:00", "17:00"][k % 4],
                       "home": h, "away": a,
                       "homeScore": random.randint(0, 5) if played else None,
                       "awayScore": random.randint(0, 5) if played else None})
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"source": "נתוני דוגמה", "sample": True, "updated": TODAY.isoformat(),
                           "matches": ms}, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(ms), "matches ->", OUT)
