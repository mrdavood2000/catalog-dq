"""From the raw looks to the tables: found.csv, week.csv and summary.csv. Needs no database."""
import glob

import numpy as np
import pandas as pd

ROWS = "not as many as expected"
SIZES = [.01, .05, .2]                                                # the three sizes that summary.csv puts together
rng = np.random.default_rng(1)


def raw(name):
    t = pd.concat([pd.read_csv(f, keep_default_na=False) for f in sorted(glob.glob(f"results/{name}.csv"))])
    t["alarm"] = t.signs.map(lambda s: any(x and x != ROWS for x in str(s).split(";")))    # the row rule belongs to the table, not to a column
    return t


healthy = raw("healthy")
# the first run of the damage in one piece also hit cells that were already empty; "run.py piece" repeated it
damage = raw("damage_*")
damage = pd.concat([damage[damage.kind != "emptied in one piece"], raw("piece_*")])
case = ["col", "kind", "size"]
copies = damage.groupby(case + ["injection"]).alarm.mean().reset_index()                   # the ten damaged copies are the units


def middle(values):
    return np.percentile(values, [2.5, 97.5])


found = damage.groupby(case).agg(looks=("alarm", "size"), found=("alarm", "mean"), changed=("changed", "mean")).reset_index()
spread = [copies[(copies[case] == r[case]).all(axis=1)].alarm.values for _, r in found.iterrows()]
found[["from", "to"]] = [middle(rng.choice(x, (2000, len(x))).mean(1)) for x in spread]
found.to_csv("results/found.csv", index=False)

# one week: seven nights of notes on the same damage, and one count of the table
count = pd.concat([pd.read_csv(f"results/count_{c}.csv") for c in ("year", "minutes")])
week = copies.assign(week=1 - (1 - copies.alarm) ** 7).groupby(case).week.mean().reset_index()
week = found.merge(count[case + ["seen"]], on=case).merge(week, on=case)
week["both"] = np.maximum(week.week, week.seen)
week.to_csv("results/week.csv", index=False)

# precision, recall and F1, when there are as many damaged nights as healthy ones
rng = np.random.default_rng(1)
false = (healthy.signs != "").groupby(healthy["look"]).max().mean()
f1 = lambda recall: 2 * recall / (recall + false + 1)
rows = []
for kind in ("emptied", "impossible", "one value", "swapped"):
    x = copies[(copies.kind == kind) & copies["size"].isin(SIZES)].alarm.values
    again = [f1(rng.choice(x, len(x)).mean()) for _ in range(2000)]
    rows.append([kind, x.mean(), x.mean() / (x.mean() + false), f1(x.mean()), *middle(again), count[(count.kind == kind) & count["size"].isin(SIZES)].seen.mean()])
summary = pd.DataFrame(rows, columns="kind recall precision f1 f1_from f1_to count_recall".split()).set_index("kind") * 100
summary.to_csv("results/summary.csv")

if __name__ == "__main__":
    print("alarms on the healthy table:", false)
    print((100 * found.pivot_table(index=["col", "kind"], columns="size", values="found")).round(0).to_string())
    print(summary.round(1).to_string())
