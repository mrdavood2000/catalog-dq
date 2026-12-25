"""How long does each look take? Run it on a quiet machine.

    python timing.py notes        the notes against the full count, 100 thousand to 50 million rows      time.csv
    python timing.py simple       the notes against the lightest count that sees empties and range       simple.csv
    python timing.py helpers      the full count, written so that three processes can share it           time_helpers.csv
    python timing.py columns      two columns against all; a sample ten times as large                   questions.csv
    python timing.py beside       the row-by-row comparison, with one process and with three             beside_time.csv
    python timing.py volume       pages read by each look                                                volume.csv
"""
import csv
import os
import sys
import time

import psycopg2

DB = psycopg2.connect(os.environ["PG"])
DB.autocommit = True
RUN = DB.cursor()
REPEATS = int(os.environ.get("REPEATS", 10))
RUN.execute("select count(*) from film")
FILMS = RUN.fetchone()[0]                                             # 12,674,625 in the published run
SIZES = {"t100k": 100_000, "t1m": 1_000_000, "t4m": 4_000_000, "film": FILMS, "t50m": 4 * FILMS}
SIMPLE = "select count(*), count(year), min(year), max(year), count(minutes), min(minutes), max(minutes) from %s"
SHARED = " union all ".join(f"""select '{c}', count(*), min({c}), max({c}), sum(n) filter (where {c} is null), sum(n), max(n)
                                from (select {c}, count(*) n from %(t)s group by 1) x""" for c in ("year", "minutes"))


def seconds(sql, processes=3):
    RUN.execute(f"set max_parallel_workers_per_gather = {processes - 1}")
    start = time.perf_counter()
    RUN.execute(sql)
    RUN.fetchall() if RUN.description else None
    return round(time.perf_counter() - start, 5)


def tables(names):
    """The first rows of the film table, or the whole of it four times; dropped again after use."""
    for t in names:
        if t != "film":
            RUN.execute(f"drop table if exists {t}")
            RUN.execute(f"create table {t} with (autovacuum_enabled = off) as select film.* from film"
                        + (", generate_series(1, 4)" if t == "t50m" else f" limit {SIZES[t]}"))
        RUN.execute(f"vacuum {t}")
        yield t, SIZES[t]
        if t != "film":
            RUN.execute(f"drop table {t}")


def save(name, head, rows):
    with open(f"results/{name}.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(head.split())
        for row in rows:
            out.writerow(row)
            f.flush()


def notes():
    for t, rows in tables(SIZES):
        RUN.execute(f"insert into look.healthy (tab, col) values ('{t}', 'year'), ('{t}', 'minutes') on conflict do nothing")
        read = f"select * from pg_stats where tablename = '{t}' and attname in ('year', 'minutes')"
        count = f"select * from look.full_count('{t}')"
        seconds(count)                                                                     # one round to warm up
        for repeat in range(REPEATS):
            yield rows, "read the notes", repeat, seconds(read)
            yield rows, "refresh and read", repeat, seconds(f"analyze {t} (year, minutes); {read}")
            yield rows, "full count", repeat, seconds(count)
            yield rows, "full count, one worker", repeat, seconds(count, 1)
    RUN.execute("drop table if exists film_yesterday; create table film_yesterday as select * from film")
    beside = "select * from look.compare('film', 'film_yesterday', 'id')"
    seconds(beside, 1)
    for repeat in range(REPEATS):
        yield FILMS, "beside yesterday", repeat, seconds(beside, 1)
    RUN.execute("drop table film_yesterday")


def simple():
    for t, rows in tables(SIZES):
        seconds(SIMPLE % t)
        for repeat in range(REPEATS):
            yield rows, "notes", repeat, seconds(f"analyze {t} (year, minutes)")
            yield rows, "simple count, one process", repeat, seconds(SIMPLE % t, 1)
            yield rows, "simple count, three processes", repeat, seconds(SIMPLE % t)


def helpers():
    for t, rows in tables(("t1m", "t4m", "film")):
        RUN.execute(f"analyze {t}")
        seconds(SHARED % {"t": t})
        for repeat in range(REPEATS):
            yield rows, repeat, seconds(SHARED % {"t": t})


def columns():
    RUN.execute("select count(*) from film")
    for repeat in range(REPEATS):
        yield "notes, two columns", repeat, seconds("analyze film (year, minutes)")
        yield "notes, all columns", repeat, seconds("analyze film")
        yield "simple count, one process", repeat, seconds(SIMPLE % "film", 1)
        yield "simple count, three processes", repeat, seconds(SIMPLE % "film")
    RUN.execute("set default_statistics_target = 1000")
    for look in range(15 * REPEATS):                                                       # its healthy range stands in side.csv
        yield "notes, larger sample, seconds", look, seconds("analyze film (year)")
        RUN.execute("select null_frac from pg_stats where tablename = 'film' and attname = 'year'")
        yield "notes, larger sample, empty share", look, RUN.fetchone()[0]


def beside():
    RUN.execute("select look.damage('film', 'year', 'swapped', 0.001)")
    for repeat in range(2):
        for processes in (3, 1):
            yield processes - 1, repeat, round(seconds("select * from look.compare('film', 'film_damaged', 'id')", processes), 2)
    RUN.execute("drop table film_damaged")


def volume():
    """ANALYZE says itself how many pages it scanned; for the count the table's own counters are read."""
    def pages():
        RUN.execute("select pg_sleep(1.5)")                                                # the counters arrive late
        RUN.execute("select pg_stat_clear_snapshot(); select heap_blks_read + heap_blks_hit from pg_statio_user_tables where relname = 'film'")
        return RUN.fetchone()[0]
    RUN.execute("set client_min_messages = info; analyze verbose film (year, minutes); set client_min_messages = warning")
    yield "notes", next(n for n in DB.notices if "scanned" in n).split("scanned ")[1].split(" of")[0]
    before = pages()
    RUN.execute("select count(*) from look.full_count('film')")
    yield "full count", pages() - before
    RUN.execute("select relpages from pg_class where relname = 'film'")
    yield "whole table", RUN.fetchone()[0]


WAYS = {"notes": ("time", "rows what repeat seconds", notes), "simple": ("simple", "rows what repeat seconds", simple),
        "helpers": ("time_helpers", "rows repeat seconds", helpers), "columns": ("questions", "what repeat value", columns),
        "beside": ("beside_time", "workers repeat seconds", beside), "volume": ("volume", "what pages", volume)}

if __name__ == "__main__":
    file, head, rows = WAYS[sys.argv[1]]
    save(file, head, rows())
