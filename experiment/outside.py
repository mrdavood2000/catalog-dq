"""The third rung: ask somebody else. The start years of series, beside those of TVmaze (CC BY-SA, tvmaze.com).

An alarm is a difference of more than one year. TVMAZE is a folder with pages of api.tvmaze.com/shows?page=N.
"""
import csv
import glob
import json
import os
import random

import psycopg2

shows = {}
for file in glob.glob(os.environ["TVMAZE"] + "/tv_*.json"):
    for s in json.load(open(file, encoding="utf-8")):
        if (s.get("externals") or {}).get("imdb") and s.get("premiered"):
            shows[s["externals"]["imdb"]] = int(s["premiered"][:4])
with psycopg2.connect(os.environ["PG"]) as db, db.cursor() as run:
    run.execute("select id, year from film where id = any (%s) and year is not null", (list(shows),))
    ours = dict(run.fetchall())
far = lambda a, b: abs(a - b) > 1
false = sum(far(y, shows[i]) for i, y in ours.items())
print(len(ours), "series; equal", sum(y == shows[i] for i, y in ours.items()), "alarms without damage", false)
rng = random.Random(1)
with open("results/outside.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow("series damage repeat damaged found alarms_without_damage".split())
    for repeat in range(100):
        ids = [i for i in ours if not far(ours[i], shows[i])]
        for damage in ("swapped", "one year off", "9999"):
            hit = rng.sample(ids, 40)
            now = dict(ours)
            for a, b in zip(hit, hit[1:] + hit[:1]):
                now[a] = ours[b] if damage == "swapped" else ours[a] + 1 if damage == "one year off" else 9999
            wrong = [i for i in hit if now[i] != ours[i]]
            out.writerow([len(ours), damage, repeat, len(wrong), sum(far(now[i], shows[i]) for i in wrong), false])
