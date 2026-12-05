#!/usr/bin/env python3
"""
סקרייפר ללוחות משחקים של ליגות ילדים ונוער מאתר ההתאחדות לכדורגל.

ההתאחדות מפרסמת את לוחות המשחקים כקובצי PDF (למשל
https://www.football.org.il/files/lohot games youth/לוח משחקי נערים א דן.pdf).
הסקריפט מוריד כל PDF מהרשימה ב-sources.txt (או קורא קובץ מקומי), מחלץ מחזורים
ומשחקים, וכותב את התוצאה ל-../app/data/matches.json.

שימוש:
    python3 scrape.py                 # קורא את sources.txt
    python3 scrape.py file1.pdf url2  # מקורות ישירות משורת הפקודה
    python3 scrape.py --dump file.pdf # מדפיס את הטקסט הגולמי (לדיבאג של הפורמט)

תלויות: requests; ו-pdftotext (poppler) או pdfplumber.
"""
import json, re, subprocess, sys, tempfile, hashlib
from datetime import datetime, date
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

HERE = Path(__file__).parent
OUT = HERE.parent / "docs" / "data" / "matches.json"

# שנתונים -> שכבת גיל (לפי playday.co.il, עונת 2026/27)
AGE_GROUPS = [
    ("טרום א", 2016), ("טרום ב", 2017), ("טרום ג", 2018),
    ("ילדים א", 2013), ("ילדים ב", 2014), ("ילדים ג", 2015),
    ("נערים א", 2010), ("נערים ב", 2011), ("נערים ג", 2012),
    ("נוער", 2008),
]

ROUND_RE = re.compile(r"מחזור\s+(\d+)\s*,?\s*(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})")
# "קבוצת בית - קבוצת חוץ 3"  או עם תוצאה: "קבוצת בית 2 - 1 קבוצת חוץ"
MATCH_RE = re.compile(r"^(?P<home>.+?)\s+-\s+(?P<away>.+?)(?:\s+(?P<num>\d{1,3}))?$")
SCORE_RE = re.compile(r"^(?P<home>.+?)\s+(?P<hs>\d{1,2})\s*[-:]\s*(?P<as>\d{1,2})\s+(?P<away>.+)$")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


def fetch(src: str) -> Path:
    if re.match(r"https?://", src):
        r = requests.get(src, timeout=60, headers={"User-Agent": "Mozilla/5.0 kids-leagues-scraper"})
        r.raise_for_status()
        tmp = Path(tempfile.gettempdir()) / (hashlib.md5(src.encode()).hexdigest() + ".pdf")
        tmp.write_bytes(r.content)
        return tmp
    return Path(src)


def pdf_text(path: Path) -> str:
    try:
        return subprocess.run(["pdftotext", "-layout", str(path), "-"],
                              capture_output=True, text=True, check=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)


def league_from(src: str, text: str):
    """שם הליגה: משורת הכותרת ב-PDF ("ליגת נערים א' דן"), ואם אין - משם הקובץ."""
    m = re.search(r"ליגת\s+[^\n]+", text)
    if m:
        name = re.sub(r"\s+", " ", m.group(0)).strip()
    else:
        name = unquote(Path(urlparse(src).path).stem).replace("לוח משחקי", "").strip()
        name = "ליגת " + name
    return name


def age_group_of(league: str):
    clean = league.replace("'", "").replace("׳", "").replace("’", "")
    for label, year in AGE_GROUPS:
        if label in clean:
            return label, year
    return None, None


def parse(text: str, src: str):
    league = league_from(src, text)
    label, year = age_group_of(league)
    matches, cur = [], None
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            continue
        r = ROUND_RE.search(line)
        if r:
            d, mth, y = int(r[2]), int(r[3]), int(r[4])
            y += 2000 if y < 100 else 0
            cur = {"round": int(r[1]), "date": date(y, mth, d).isoformat()}
            continue
        if cur is None:
            continue
        t = TIME_RE.search(line)
        time_ = t.group(0) if t else None
        body = TIME_RE.sub("", line).strip() if t else line
        hs = as_ = None
        s = SCORE_RE.match(body)
        if s:
            home, away, hs, as_ = s["home"], s["away"], int(s["hs"]), int(s["as"])
        else:
            m = MATCH_RE.match(body)
            if not m:
                continue
            home, away = m["home"], m["away"]
        home, away = home.strip(" -"), away.strip(" -")
        if len(home) < 3 or len(away) < 3:
            continue
        matches.append({
            "league": league, "ageGroup": label, "birthYear": year,
            "round": cur["round"], "date": cur["date"], "time": time_,
            "home": home, "away": away, "homeScore": hs, "awayScore": as_,
        })
    return matches


def main():
    args = sys.argv[1:]
    if args and args[0] == "--dump":
        print(pdf_text(fetch(args[1])))
        return
    sources = args or [l.strip() for l in (HERE / "sources.txt").read_text(encoding="utf-8").splitlines()
                       if l.strip() and not l.startswith("#")]
    all_matches, report = [], []
    for src in sources:
        try:
            ms = parse(pdf_text(fetch(src)), src)
            all_matches += ms
            report.append((src, len(ms)))
        except Exception as e:
            report.append((src, f"שגיאה: {e}"))
    for src, n in report:
        print(f"{n!s:>8}  {src}")
    if not all_matches:
        sys.exit("לא נמצאו משחקים. הריצו עם --dump כדי לראות איך נראה הטקסט ב-PDF.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": "football.org.il", "sample": False,
        "updated": datetime.now().isoformat(timespec="seconds"),
        "matches": all_matches,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"נכתבו {len(all_matches)} משחקים אל {OUT}")


if __name__ == "__main__":
    main()
