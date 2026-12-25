"""Real errors: what people corrected in the football table in eight years, put back again.

changes.csv holds every changed cell of 277 versions of the table with its kind (see changes.py):
E true error, N another name for the same thing, T another label of the event, the rest is ordinary life.
"""
import collections
import csv
import itertools
import os

import psycopg2

DB = psycopg2.connect(os.environ["PG"])
DB.autocommit = True
RUN = DB.cursor()
NAMES = "day home away home_score away_score cup city country neutral".split()
COL = dict(date="day", home_team="home", away_team="away", home_score="home_score", away_score="away_score", tournament="cup",
           city="city", country="country", neutral="neutral")


def ask(sql, *values):
    RUN.execute(sql, values)
    return RUN.fetchall()


def store(table, rows):
    RUN.execute(f"drop table if exists {table}; create table {table} (n int, day text, home text, away text, home_score int, away_score int, "
                "cup text, city text, country text, neutral text) with (autovacuum_enabled = off)")
    import io
    text = "".join("\t".join([str(i)] + ["\\N" if c in ("", "NA") else c for c in r]) + "\n" for i, r in enumerate(rows))
    RUN.copy_expert(f"copy {table} from stdin", io.StringIO(text))


def look(table, times):
    """How many looks raise an alarm, for every column, judged by the healthy table."""
    seen = collections.Counter()
    for _ in range(times):
        n = ask("select look.take(%s, %s)", table, NAMES)[0][0]
        for (c,) in ask("""select distinct m.col from look.note m join look.healthy h on h.tab = 'fb' and h.col = m.col, look.judge(m, h) j
                           where m.look = %s and j.col <> '(rows)'""", n):
            seen[c] += 1
        seen["any"] += bool(ask("""select 1 from look.note m join look.healthy h on h.tab = 'fb' and h.col = m.col, look.judge(m, h) j
                                   where m.look = %s and j.col <> '(rows)' limit 1""", n))
    return seen


with open(os.environ["FOOTBALL"], encoding="utf-8") as f:
    healthy = [row for row in csv.reader(f)][1:]
place = {}
for i, r in enumerate(healthy):
    place.setdefault(tuple(r[:3]), i)
changes = []
for x in csv.DictReader(open("changes.csv", encoding="utf-8")):
    if x["kind"][0] in "ENT" and x["old"] not in ("", "NA"):
        i, c = place.get(tuple(x["nrow"].split("|")[:3])), COL[x["col"]]
        if i is not None and healthy[i][NAMES.index(c)] == x["new"]:         # still the value that stands there today
            changes.append((x["ver"], x["kind"], c, i, x["old"], x["new"]))


def back(some):
    rows = [list(r) for r in healthy]
    for _, _, c, i, old, _ in some:
        rows[i][NAMES.index(c)] = old
    store("fb_back", rows)


store("fb", healthy)
ask("select look.learn('fb', %s, 200)", NAMES)
quiet = look("fb", 200)
errors = [c for c in changes if c[1][0] == "E" and c[1] != "E neutral flag"]
with open("results/football.csv", "w", newline="", encoding="utf-8") as f:
    out = csv.writer(f)
    out.writerow("what version col old new cells looks seen".split())
    out.writerows(["healthy table", "", c, "", "", 0, 200, quiet[c]] for c in NAMES + ["any"])
    for name, some in (("all errors at once", errors), ("all errors and the neutral flag", [c for c in changes if c[1][0] == "E"])):
        back(some)
        seen, cells = look("fb_back", 200), collections.Counter(c[2] for c in some)
        for c in NAMES + ["any"]:
            out.writerow([name, "", c, "", "", cells[c] if c != "any" else len(some), 200, seen[c]])
        print(name, len(some), dict(cells), dict(seen))
    key = lambda c: c[0]
    for version, some in itertools.groupby(sorted(errors, key=key), key):
        some = list(some)
        back(some)
        out.writerow(["errors of one version", version, "any", "", "", len(some), 20, look("fb_back", 20)["any"]])
    f.flush()
    key = lambda c: (c[0], c[2], c[4], c[5])
    for (version, col, old, new), some in itertools.groupby(sorted((c for c in changes if c[1][0] in "NT"), key=key), key):
        some = list(some)
        if len(some) >= 20:
            back(some)
            out.writerow(["harmless" if some[0][1][0] == "N" else "relabelled", version, col, old, new, len(some), 20, look("fb_back", 20)[col]])
RUN.execute("drop table fb_back")
