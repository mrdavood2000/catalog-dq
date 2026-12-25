"""The charts: python figures.py en   or   python figures.py fa. Needs no database."""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fonts
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

LANGUAGE = sys.argv[1] if len(sys.argv) > 1 else "en"
WORDS = {
    "impossible": ("Year became impossible (9999)", "سال ناممکن شد (۹۹۹۹)"),
    "emptied": ("Year was emptied", "سال خالی شد"),
    "one value": ("Every damaged year became 2000", "همه یک سال شد (۲۰۰۰)"),
    "swapped": ("Years were swapped between rows", "سال‌ها جابه‌جا شد"),
    "count": ("count the whole table", "شمردن کل جدول"),
    "notes": ("the database's own notes", "فقط یادداشت‌ها"),
    "share": ("damaged rows, percent", "چند درصد سطرها خراب شد"),
    "seen": ("seen, times out of 100", "چند بار از صد بار دیده شد"),
    "refresh": ("notes, with their refresh", "یادداشت‌ها، با تازه‌کردنشان"),
    "read": ("notes, only read", "یادداشت‌ها، فقط خواندن"),
    "rows": ("rows", "شمار سطرها"),
    "seconds": ("seconds", "ثانیه"),
    "sizes": (["100 k", "1 M", "4 M", "12.7 M", "50 M"], ["۱۰۰ هزار", "۱ میلیون", "۴ میلیون", "۱۲٫۷ میلیون", "۵۰ میلیون"]),
    "error": ("real error", "غلط واقعی"),
    "rename": ("harmless\nrenaming", "تغییر نام\nبی‌ضرر"),
    "did": ("an alarm in 19 or 20 of 20 looks", "یادداشت‌ها دیدند"),
    "did not": ("fewer", "یادداشت‌ها ندیدند"),
    "change": ("size of the change, share of the table", "اندازه‌ی تغییر، به سهم سطرهای جدول"),
}
t = lambda word: WORDS[word][LANGUAGE == "fa"]
number = lambda n: str(n).translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")) if LANGUAGE == "fa" else str(n)
INK, NOTES, COUNT, GREY = "#1f2d2a", "#2a78d6", "#e5662c", "#9aa5a1"
for f in fonts.findSystemFonts():                                     # the chart font, if it is installed
    if "Vazirmatn-" in f:
        fonts.fontManager.addfont(f)
if any(f.name == "Vazirmatn" for f in fonts.fontManager.ttflist):
    plt.rcParams["font.family"] = "Vazirmatn"
plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False})


def save(figure, name, **where):
    figure.tight_layout(**where)
    figure.savefig(f"../figures/{name}.png" if LANGUAGE == "en" else f"results/{name}_fa.png", dpi=150 if LANGUAGE == "en" else 220)
    plt.close(figure)


def seen():
    found, count = pd.read_csv("results/found.csv"), pd.read_csv("results/count_year.csv")
    found = found[found.col == "year"]
    size = sorted(found["size"].unique())
    figure, axes = plt.subplots(2, 2, figsize=(9.6, 6.6), sharex=True, sharey=True)
    order = [axes[0][1], axes[0][0], axes[1][1], axes[1][0]] if LANGUAGE == "fa" else axes.flat      # from the reader's first side
    for axis, kind in zip(order, ("impossible", "emptied", "one value", "swapped")):
        r, c = (x[x.kind == kind].sort_values("size") for x in (found, count))
        axis.plot(range(7), 100 * c.seen, color=COUNT, marker="s", ms=9, lw=2, label=t("count"))
        axis.fill_between(range(7), 100 * r["from"], 100 * r["to"], color=NOTES, alpha=.18, lw=0)
        axis.plot(range(7), 100 * r.found, color=NOTES, marker="o", ms=6, lw=2, label=t("notes"))
        axis.set_title(t(kind), fontsize=14, fontweight="bold", color=INK)
        axis.set_yticks([0, 50, 100], [number(v) + ("٪" if LANGUAGE == "fa" else "") for v in (0, 50, 100)])
        axis.set_xticks(range(7), [number(f"{100 * v:g}") for v in size])
        axis.grid(axis="y", color="#e6eae8"); axis.set_axisbelow(True); axis.tick_params(length=0, colors=INK)
    figure.supxlabel(t("share"), fontsize=13); figure.supylabel(t("seen"), fontsize=13)
    handles, names = axes[0][0].get_legend_handles_labels()
    figure.legend(handles[::-1], names[::-1], loc="upper center", ncol=2, frameon=False)
    save(figure, "seen", rect=(0, 0, 1, .94))


def time():
    s = pd.read_csv("results/time.csv").groupby(["rows", "what"]).seconds.median().unstack().dropna(subset=["refresh and read"])
    figure, axis = plt.subplots(figsize=(8.4, 4.4))
    axis.plot(s.index, s["full count"], color=COUNT, marker="s", ms=8, lw=2, label=t("count"))
    axis.plot(s.index, s["refresh and read"], color=NOTES, marker="o", ms=8, lw=2, label=t("refresh"))
    axis.plot(s.index, s["read the notes"], color=NOTES, marker="o", ms=5, lw=1.5, ls=":", label=t("read"))
    axis.set_xscale("log"); axis.set_yscale("log")
    axis.set_xticks(s.index, t("sizes")); axis.minorticks_off()
    axis.set_yticks([.001, .01, .1, 1, 10], [number(v) for v in ("0.001", "0.01", "0.1", "1", "10")])
    axis.set_xlabel(t("rows")); axis.set_ylabel(t("seconds")); axis.grid(axis="y", color="#e6eae8"); axis.tick_params(length=0)
    axis.legend(frameon=False, loc="upper left", fontsize=12)
    save(figure, "time")


def football():
    r = pd.read_csv("results/football.csv")
    r["share"], r["found"] = 100 * r.cells / 50093, r.seen / r.looks
    rng = np.random.default_rng(4)
    figure, axis = plt.subplots(figsize=(9.2, 3.9))
    for y, what in ((1, "errors of one version"), (0, "harmless")):
        x = r[r.what == what]
        yes, place = x.found >= .95, y + rng.uniform(-.2, .2, len(x))
        axis.scatter(x.share[~yes], place[~yes], s=70, facecolors="none", edgecolors=GREY, lw=1.6)
        axis.scatter(x.share[yes], place[yes], s=80, color=COUNT)
    axis.set_xscale("log"); axis.set_xlim(.0015, 9); axis.set_ylim(-.5, 1.5)
    axis.set_xticks([.002, .01, .1, 1, 5], [number(v) + ("٪" if LANGUAGE == "fa" else "%") for v in ("0.002", "0.01", "0.1", "1", "5")]); axis.minorticks_off()
    axis.set_yticks([1, 0], [t("error"), t("rename")], fontsize=14)
    axis.set_xlabel(t("change")); axis.grid(axis="x", color="#e6eae8"); axis.set_axisbelow(True); axis.tick_params(length=0)
    handles = [plt.Line2D([], [], ls="", marker="o", ms=9, color=COUNT), plt.Line2D([], [], ls="", marker="o", ms=9, mfc="none", mec=GREY, mew=1.6)]
    figure.legend(handles, [t("did"), t("did not")], loc="upper center", ncol=2, frameon=False)
    save(figure, "football", rect=(0, 0, 1, .92))


if __name__ == "__main__":
    seen(); time(); football()
