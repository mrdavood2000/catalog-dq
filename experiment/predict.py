"""What we expected, written down before the main experiment: 30,000 rows drawn blindly from the table, nothing else.

Needs only how often every value occurs. The same alarm rule is played on simulated notes.     predictions.csv
"""
import csv

import numpy as np

from run import SIZES, ask

SAMPLE, LEARNED, NIGHTS = 30_000, 200, 1000
ORDINARY = {"year": 2000, "minutes": 90}
rng = np.random.default_rng(1)
rows = []
for col in ("year", "minutes"):
    often = ask(f"select {col}, count(*)::float8 from film where {col} is not null group by 1 order by 1")
    everything = ask("select count(*)::float8 from film")[0][0]
    values = np.array([v for v, _ in often], float)
    usual = np.array([n for _, n in often]) / everything
    usual = np.append(usual, 1 - sum(n for _, n in often) / everything)                    # the last place is the empty cells

    def draw(shares, times):
        """Count what a sample holds; one more place at the end if there is an impossible value."""
        return rng.multinomial(SAMPLE, shares, size=times)

    def notes(c):                                                     # share empty, lowest, highest, biggest jump of one value
        filled = c[:, :-1]
        return np.c_[c[:, -1] / SAMPLE, values[(filled > 0).argmax(1)], values[len(values) - 1 - (filled[:, ::-1] > 0).argmax(1)],
                     (filled / SAMPLE - usual[:-1]).max(1)]

    learned = notes(draw(usual, LEARNED))
    low, high = learned.min(0), learned.max(0)

    def alarms(n):
        return [(n[:, 0] < low[0]) | (n[:, 0] > high[0]), (n[:, 1] < low[1]) | (n[:, 2] > high[2]), n[:, 3] > high[3]]

    def add(kind, size, rules):
        rows.append([col, kind, size] + [round(100 * r.mean(), 1) for r in rules] + [round(100 * np.any(rules, 0).mean(), 1)])

    add("nothing", 0, alarms(notes(draw(usual, NIGHTS))))
    for kind in ("emptied", "impossible", "one value", "swapped"):
        for size in SIZES:
            shares, odd = usual.copy(), []
            if kind != "swapped":
                shares[:-1] *= 1 - size / (1 - usual[-1])
            if kind == "emptied":
                shares[-1] = 1 - shares[:-1].sum()
            if kind == "impossible":
                odd = [size]
            if kind == "one value":
                shares[np.searchsorted(values, ORDINARY[col])] += size
            c = draw(np.r_[shares, odd] / (shares.sum() + sum(odd)), NIGHTS)
            rules = alarms(notes(c[:, :len(shares)]))
            if odd:
                rules[1] |= c[:, -1] > 0
            add(kind, size, rules)
with open("results/predictions.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow("col,kind,size,empty rule,range rule,one-value rule,any rule".split(","))
    out.writerows(rows)
