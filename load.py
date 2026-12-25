"""Bring the two public data sets into PostgreSQL.

    python load.py film        titles of films, series and their episodes (IMDb, about 12.7 million rows)
    python load.py football    results of international football matches (CC0, about 50 thousand rows), to try the tool on

IMDb allows personal, non-commercial use of these files and does not allow handing them on.
So they are downloaded here and are not part of this repository.
"""
import csv
import gzip
import io
import os
import sys
import urllib.request

import psycopg2

PLACE = os.environ.get("PG", "host=localhost dbname=look user=postgres password=look")
IMDB = "https://datasets.imdbws.com/title.%s.tsv.gz"
FOOTBALL = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"


def fetch(address, file):
    if not os.path.exists(file):
        urllib.request.urlretrieve(address, file + ".part")
        os.replace(file + ".part", file)                         # a broken download is not taken for a whole one
    return file


def imdb(name):
    """Rows of an IMDb file. An empty cell is written \\N there."""
    with gzip.open(fetch(IMDB % name, f"title.{name}.tsv.gz"), "rt", encoding="utf-8", newline="\n") as f:
        next(f)
        for line in f:
            yield [None if cell == "\\N" else cell for cell in line.rstrip("\n").split("\t")]


def films():
    rating = {row[0]: row[1] for row in imdb("ratings")}
    for name, kind, title, _, adult, year, _, minutes, genres in imdb("basics"):
        if adult == "0" and "Adult" not in (genres or ""):       # what IMDb itself marks as adult is left out
            yield name, kind, title, year, minutes, rating.get(name)


def matches():
    with open(fetch(FOOTBALL, "results.csv"), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            yield [None if row[c] in ("NA", "") else row[c] for c in
                   ("date", "home_team", "away_team", "home_score", "away_score", "tournament", "city", "country", "neutral")]


class Stream(io.TextIOBase):
    """Hand the rows to COPY piece by piece, so that the whole file never sits in memory."""

    def __init__(self, rows):
        self.rows, self.rest = rows, ""

    def readable(self):
        return True

    def read(self, size):
        parts, length = [self.rest], len(self.rest)
        for row in self.rows:
            line = "\t".join("\\N" if c is None else " ".join(c.replace("\\", "\\\\").splitlines()).replace("\t", " ") for c in row) + "\n"
            parts.append(line)
            length += len(line)
            if length >= size:
                break
        text = "".join(parts)
        self.rest = text[size:]
        return text[:size]


TABLES = {
    "film": ("id text, kind text, title text, year int, minutes int, rating float8", films),
    "football": ("day date, home text, away text, home_score int, away_score int, cup text, city text, country text, neutral bool", matches),
}

if __name__ == "__main__":
    table = sys.argv[1]
    columns, rows = TABLES[table]
    with psycopg2.connect(PLACE) as db, db.cursor() as run:
        run.execute(f"drop table if exists {table}; create table {table} ({columns}) with (autovacuum_enabled = off)")
        run.copy_expert(f"copy {table} from stdin", Stream(rows()), 1 << 20)
        run.execute(f"select count(*) from {table}")
        print(table, run.fetchone()[0], "rows")
