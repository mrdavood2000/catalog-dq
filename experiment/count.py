"""The second rung on the same damage, and loads that did not arrive.

The exact count has no sampling, so one copy of every damage is enough. It alarms when a share moves more than it
moved in an ordinary week of the film data (two weeks of December 2026: 0.021 and 0.055 points), or the range grows.
"""
import csv
import sys

from run import IMPOSSIBLE, ORDINARY, RUN, SIZES, ask

EMPTY, JUMP = 0.00021, 0.00055
worker, table = int(sys.argv[1]), f"count_{sys.argv[1]}"
RUN.execute(f"drop table if exists {table}; create table {table} with (autovacuum_enabled = off) as select * from film; set work_mem = '700MB'")
if worker < 2:
    col = ("year", "minutes")[worker]
    shares = f"select {col}::text, count(*)::float8 / sum(count(*)) over () from %s group by 1"
    before = dict(ask(shares % table))
    ends = ask(f"select min({col}), max({col}) from {table}")[0]
    with open(f"results/count_{col}.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow("col kind size changed empty_moved jump range seen".split())
        for kind in ("emptied", "impossible", "one value", "swapped"):
            for size in SIZES:
                value = ORDINARY[col] if kind == "one value" else IMPOSSIBLE[col]
                changed = ask("select look.damage(%s, %s, %s, %s, 0.7, %s)", table, col, kind, size, value)[0][0]
                after = dict(ask(shares % (table + "_damaged")))
                moved = abs(after.get(None, 0) - before.get(None, 0))
                jump = max(after[v] - before.get(v, 0) for v in after if v is not None)
                now = ask(f"select min({col}), max({col}) from {table}_damaged")[0]
                out.writerow([col, kind, size, changed, moved, jump, now != ends, moved > EMPTY or jump > JUMP or now != ends])
                f.flush()
else:
    low, high = ask("select rows_from, rows_to from look.healthy where tab = 'film' and col = 'year'")[0]
    with open("results/arrived.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow("missing look rows seen".split())
        for missing in (260, 1300, 2600, 9000, 18000, 36000):
            ask("select look.hold_back(%s, %s)", table, missing)
            for look in range(100):
                n = ask("select look.take(%s, '{year}')", table + "_damaged")[0][0]
                rows = ask("select rows from look.note where look = %s", n)[0][0]
                out.writerow([missing, look, rows, not low <= rows <= high])
            f.flush()
RUN.execute(f"drop table {table}, {table}_damaged")
