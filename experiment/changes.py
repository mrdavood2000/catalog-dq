"""Every cell that people changed in the football table since 2018, and what kind of change it was.

    git clone https://github.com/martj42/international_results
    python changes.py international_results            writes changes.csv

Kinds: E a real error, N another name for the same thing, T another label for the event, F an empty cell filled,
O home and away turned round, A a result replaced by an awarded 3-0, X a broken line or a score entered too early.
What no rule can decide stands in judged.csv. It was sorted with the help of an AI tool; a second, blind pass over
150 changes agreed in 149. Look at a sample before you trust it.
"""
import csv
import io
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher

LAST = "2026-12-25"                                                   # versions after this day are left out


def git(*words):
    return subprocess.run(["git", "-C", sys.argv[1], *words], check=True, capture_output=True).stdout.decode("utf-8")


def versions():
    """The table as it stood after every commit of the main line, oldest first."""
    for line in git("log", "--reverse", "--first-parent", "--abbrev=7", "--date=short", "--format=%h %cd", f"--until={LAST} 23:59", "--", "results.csv").splitlines():
        name, day = line.split()
        table = [tuple(r) + ("",) * (9 - len(r)) for r in csv.reader(io.StringIO(git("show", f"{name}:results.csv"))) if r]   # one version had a broken line
        yield name, day, table[0], table[1:]


def days(a, b):
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 999


def same_match(r, m):
    """Two rows whose date or teams differ: are they still the same match? If so, what was corrected?"""
    apart, equal, teams = days(r[0], m[0]), sum(p == q for p, q in zip(r, m)), (r[1] == m[1]) + (r[2] == m[2])
    if {r[1], r[2]} == {m[1], m[2]} and teams == 0 and apart <= 3:
        return "turned"
    if teams == 2 and (apart <= 31 or equal >= 8 or equal >= 7 and apart <= 400):
        return "date"
    if teams == 1 and (apart == 0 and equal >= 6 or apart <= 3 and equal >= 7) or teams == 0 and apart == 0 and equal >= 7:
        return "team"


def pair(old, new):
    """Which row became which: first by date and teams, then the most similar of the rest."""
    pairs, by, rest = [], defaultdict(list), []
    for r in new:
        by[r[:3]].append(r)
    for r in old:
        if by.get(r[:3]):
            m = max(by[r[:3]], key=lambda x: sum(p == q for p, q in zip(x, r)))
            by[r[:3]].remove(m)
            pairs.append((r, m, ""))
        else:
            rest.append(r)
    left = [r for rows in by.values() for r in rows]
    near = defaultdict(set)
    for i, r in enumerate(left):
        for key in (("home", r[1]), ("away", r[2]), ("home", r[2]), ("away", r[1]), ("day", r[0])):
            near[key].add(i)
    guesses = []
    for j, r in enumerate(rest):
        for i in near[("home", r[1])] | near[("away", r[2])] | near[("day", r[0])]:
            how = same_match(r, left[i])
            if how:
                guesses.append((-sum(p == q for p, q in zip(r, left[i])), days(r[0], left[i][0]), j, i, how))
    used, taken = set(), set()
    for _, _, j, i, how in sorted(guesses):
        if j not in used and i not in taken:
            used.add(j)
            taken.add(i)
            pairs.append((rest[j], left[i], how))
    return pairs, [r for j, r in enumerate(rest) if j not in used]


def plain(name):
    for a, b in (("ı", "i"), ("ø", "o"), ("ł", "l"), ("ß", "ss"), ("đ", "d")):
        name = name.lower().replace(a, b)
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode())


JUDGED = {(r["col"], r["old"], r["new"]): r["kind"] for r in csv.DictReader(open("judged.csv", encoding="utf-8"))}


def kind(version, col, old, new, was, now, how, countries):
    team = col in ("home_team", "away_team")
    if any(cell.startswith("0FIFA World Cup") for cell in was + now):
        return "X broken line (lost comma) / its repair"
    if old in ("NA", ""):
        return "F empty filled"
    if new in ("NA", ""):
        return "X emptied again (score entered too early)"
    if "NA" in was[3:5]:
        return "F fixture not yet played, plan changed"
    if how == "turned" and (team or col in ("home_score", "away_score", "neutral")):
        return "O home/away order turned round"
    if col in ("date", "neutral"):
        return "E date" if col == "date" else "E neutral flag"
    if ("team" if team else col, old, new) in JUDGED:
        return JUDGED["team" if team else col, old, new]
    if team or col == "country":
        return "N team/country name"
    if col == "city":
        if SequenceMatcher(None, plain(old), plain(new)).ratio() >= .72:
            return "N city spelling/name"
        elsewhere = old in countries or "Stadium" in old or "Cup" in old or old in ("United States", "New Jersey")
        return "E city (country/stadium/cup typed as city)" if elsewhere else "E city"
    if col == "tournament":
        return "T Friendly -> named event" if old == "Friendly" else "T moved to another event"
    if old == "00":
        return "N score written 00"
    if sorted(now[3:5]) == ["0", "3"] and version in ("ca84241", "e5e11da", "946e894"):
        return "A score replaced by 3-0 (looks awarded)"
    return "E score"


if __name__ == "__main__":
    all_versions = list(versions())
    countries = {cell for row in all_versions[-1][3] for cell in (row[7], row[1])}
    with open("changes.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("ver vdate col old new kind orow nrow".split())
        for (_, _, _, before), (name, day, _, after) in zip(all_versions, all_versions[1:]):
            a, b = Counter(before), Counter(after)
            pairs, gone = pair(list((a - b).elements()), list((b - a).elements()))
            for was, now, how in pairs:
                for col, old, new in zip(all_versions[0][2], was, now):
                    if old != new:
                        out.writerow([name, day, col, old, new, kind(name, col, old, new, was, now, how, countries), "|".join(was), "|".join(now)])
            for was in gone:
                out.writerow([name, day, "ROW_REMOVED", "", "", "row removed", "|".join(was), ""])
    print(len(all_versions), "versions")
