"""The main experiment: how big must damage be before the notes show it?

    python run.py healthy          200 looks to learn, 200 more to count the alarms without a cause
    python run.py damage 0 3       worker 0 of 3: damaged copies, ten looks at each
    python run.py piece 0 3        only the damage in one piece, again
"""
import csv
import itertools
import os
import sys
import zlib

import psycopg2

DB = psycopg2.connect(os.environ["PG"])
DB.autocommit = True
RUN = DB.cursor()
SIZES = [0.00001, 0.0001, 0.001, 0.003, 0.01, 0.05, 0.2]
IMPOSSIBLE, ORDINARY = {"year": "9999", "minutes": "-1"}, {"year": "2000", "minutes": "90"}
KINDS = ["emptied", "impossible", "one value", "swapped", "emptied in one piece"]
HEAD = "col kind size injection changed look empty low high jump ordered rows signs".split()


def ask(sql, *values):
    RUN.execute(sql, values)
    return RUN.fetchall()


def looks(table, cols, times):
    """Look at a table and judge every look by what the healthy film table showed."""
    for look in range(times):
        n = ask("select look.take(%s, %s)", table, cols)[0][0]
        for row in ask("""select m.col, m.empty, m.low, m.high, look.jump(m.common, h.usual, h.rare), m.ordered, m.rows,
                          (select coalesce(string_agg(sign, ';'), '') from look.judge(m, h))
                          from look.note m join look.healthy h on h.tab = 'film' and h.col = m.col where m.look = %s""", n):
            yield look, row


def in_one_piece(table, col, size, seed):
    """The same number of filled cells, but side by side, as when one part of a load goes wrong."""
    rows, filled = ask(f"select count(*), count({col}) from {table}")[0]
    lost = round(size * rows)
    start = int(seed * (filled - lost))
    cols = ", ".join(f"case when n between {start + 1} and {start + lost} then null else {c} end as {c}" if c == col else c
                     for c in ("id", "kind", "title", "year", "minutes", "rating"))
    RUN.execute(f"""set synchronize_seqscans = off; drop table if exists {table}_damaged;
                    create table {table}_damaged with (autovacuum_enabled = off) as
                    select {cols} from (select *, case when {col} is not null then count({col}) over (rows unbounded preceding) end n
                                        from {table}) t""")
    return lost


def healthy():
    before = ask("select coalesce(max(look), 0) from look.note")[0][0]
    ask("select look.learn('film', '{year,minutes}', 200)")
    with open("results/healthy.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(HEAD)
        for look, (col, *note) in looks("film", ["year", "minutes"], 200):
            out.writerow([col, "nothing", 0, 0, 0, look, *note])
    with open("results/learned.csv", "w", newline="") as f:              # what the healthy range was learned from, and the looks above
        out = csv.writer(f)
        out.writerow("set look col rows empty ordered".split())
        for n, *note in ask("""select dense_rank() over (order by look) - 1, col, rows, empty, ordered from look.note
                               where tab = 'film' and look > %s order by look, col""", before):
            out.writerow([n // 200, n % 200, *note])


def damage(worker, workers, kinds=KINDS):
    table = f"film_{worker}"
    RUN.execute(f"drop table if exists {table}; create table {table} with (autovacuum_enabled = off) as select * from film; set work_mem = '700MB'")
    jobs = [j for j in itertools.product(range(10), kinds, SIZES, ("year", "minutes")) if j[1] != KINDS[4] or j[2] in (0.001, 0.01, 0.05)]
    with open(f"results/{'damage' if kinds is KINDS else 'piece'}_{worker}.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(HEAD)
        for injection, kind, size, col in jobs[worker::workers]:
            seed = zlib.crc32(f"{injection} {kind} {size} {col}".encode()) / 2 ** 32
            if kind == KINDS[4]:
                changed = in_one_piece(table, col, size, seed)
            else:
                value = ORDINARY[col] if kind == "one value" else IMPOSSIBLE[col]
                changed = ask("select look.damage(%s, %s, %s, %s, %s, %s)", table, col, kind, size, seed, value)[0][0]
            for look, (_, *note) in looks(table + "_damaged", [col], 10):
                out.writerow([col, kind, size, injection, changed, look, *note])
            f.flush()


if __name__ == "__main__":
    if sys.argv[1] == "healthy":
        healthy()
    else:                                          # "piece" repeats only the damage in one piece
        damage(int(sys.argv[2]), int(sys.argv[3]), KINDS if sys.argv[1] == "damage" else KINDS[4:])
