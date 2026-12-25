"""What the healthy range rests on: limits.csv, and how far the result depends on it (relearn.csv, arrived_seen.csv).

learned.csv holds 600 looks at the healthy table: set 0 was used for learning, set 1 to count the alarms without a cause,
and set 2 is the second learning, copied by hand from look.note.
Needs no database.
"""
import glob

import numpy as np
import pandas as pd

rng = np.random.default_rng(1)
looks = pd.read_csv("results/learned.csv")
one = looks[looks.set == 0].groupby("col")
limits = one.agg(looks=("look", "size"), empty_from=("empty", "min"), empty_to=("empty", "max"), rows_from=("rows", "min"), rows_to=("rows", "max"),
                 ordered_from=("ordered", "min"), ordered_to=("ordered", "max"))
limits.to_csv("results/limits.csv")
read = lambda name: pd.concat([pd.read_csv(f, keep_default_na=False) for f in sorted(glob.glob(f"results/{name}_*.csv"))])
damage = pd.concat([read("damage").query("kind == 'emptied'"), read("piece")])
RULES = {"lowest and highest": lambda s: (s.min(), s.max()),
         "three deviations": lambda s: (s.mean() - 3 * s.std(ddof=1), s.mean() + 3 * s.std(ddof=1))}


def outside(x, learned, rule="lowest and highest"):
    low, high = RULES[rule](learned)
    return 100 * np.mean((x < low) | (x > high))


rows = []
for rule in RULES:
    for col, kind, size in (("year", "emptied", .003), ("year", "emptied", .01), ("minutes", "emptied", .003), ("minutes", "emptied", .01),
                            ("minutes", "emptied in one piece", .01)):
        x = damage[(damage.col == col) & (damage.kind == kind) & (damage["size"] == size)]["empty"].values
        own = looks[looks.col == col]
        sets = [own[own.set == s]["empty"].values for s in range(3)]
        all_looks = own["empty"].values
        drawn = np.array([outside(x, rng.normal(all_looks.mean(), all_looks.std(), 200), rule) for _ in range(5000)])
        rows.append([rule, col, kind, size, *(outside(x, s, rule) for s in sets), *np.percentile(drawn, [2.5, 50, 97.5]), 100 * (drawn < 80).mean(),
                     outside(np.concatenate(sets[1:]), sets[0], rule)])
relearn = pd.DataFrame(rows, columns="rule col kind size set_0 set_1 set_2 drawn_from drawn_middle drawn_to drawn_below_80 false_alarms".split())
relearn.round({c: 2 for c in relearn.columns[4:]}).to_csv("results/relearn.csv", index=False)

arrived = pd.read_csv("results/arrived.csv")
seen = (arrived.rows < limits.rows_from.min()) | (arrived.rows > limits.rows_to.max())
seen = (100 * seen.groupby(arrived.missing).mean()).rename("seen")
seen.to_csv("results/arrived_seen.csv")

if __name__ == "__main__":
    print(limits.to_string(), relearn.round({c: 1 for c in relearn.columns[4:]}).to_string(), seen.to_string(), sep="\n\n")
