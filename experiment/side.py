"""Two side tests on emptied years: a finer or coarser sample, and notes that were not refreshed."""
import csv
import zlib

from run import RUN, ask

with open("results/side.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow("test size injection look empty from to".split())
    copies = []
    for size in (0.001, 0.003, 0.01):
        for injection in range(3):
            ask("select look.damage('film', 'year', 'emptied', %s, %s)", size, zlib.crc32(f"side {size} {injection}".encode()) / 2 ** 32)
            RUN.execute(f"drop table if exists side_{len(copies)}; alter table film_damaged rename to side_{len(copies)}")
            copies.append((f"side_{len(copies)}", size, injection))
    for target, learn in ((10, 200), (100, 200), (1000, 100)):
        RUN.execute(f"set default_statistics_target = {target}")
        ask("select look.learn('film', '{year}', %s)", learn)
        low, high = ask("select empty_from, empty_to from look.healthy where tab = 'film' and col = 'year'")[0]
        for table, size, injection in copies:
            for look in range(10):
                n = ask("select look.take(%s, '{year}')", table)[0][0]
                out.writerow([target, size, injection, look, ask("select empty from look.note where look = %s", n)[0][0], low, high])
        f.flush()
    RUN.execute("set default_statistics_target = 100")
    ask("select look.learn('film', '{year}', 200)")
    # the notes of the healthy table, then a fifth of the years are lost and nobody refreshes them
    RUN.execute("drop table if exists stale; create table stale with (autovacuum_enabled = off) as select * from film where id < 'tt0500000'; analyze stale")
    before = ask("select null_frac from pg_stats where tablename = 'stale' and attname = 'year'")[0][0]
    RUN.execute("update stale set year = null where random() < 0.2")
    after = ask("select null_frac from pg_stats where tablename = 'stale' and attname = 'year'")[0][0]
    out.writerow(["not refreshed", 0.2, 0, 0, after, before, before])
    for table, _, _ in copies:
        RUN.execute(f"drop table {table}")
    RUN.execute("drop table stale")
