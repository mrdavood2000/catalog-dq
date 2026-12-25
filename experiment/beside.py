"""Does comparing with yesterday find what the notes and the count cannot see? Swapped years, one damaged copy per size."""
import csv

from run import RUN, ask

with open("results/beside.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow("kind size changed reported other_cells".split())
    for size in (.00001, .001, .01, .2):
        ask("select look.damage('film', 'year', 'swapped', %s, 0.5)", size)
        really = ask("select count(*) from film a join film_damaged b using (id) where a.year is distinct from b.year")[0][0]
        said = dict(ask("select * from look.compare('film', 'film_damaged', 'id')"))
        out.writerow(["swapped", size, really, said.pop("year changed"), sum(said.values())])
        f.flush()
RUN.execute("drop table film_damaged")
