# The experiment

Run the scripts from this folder, with `PG` set and `look.sql`, `damage.sql` and the film table loaded. They write to `results/` (`changes.py` beside itself, `figures.py` to `../figures`) and **overwrite** the numbers of 25 December 2026 that stand there. Start with `run.py healthy`: without it the other runs have nothing to compare with. PostgreSQL 16.16, 4 cores at 2.1 GHz, 15.7 GB of memory, default settings, automatic ANALYZE switched off for the tables.

| Question | Script | Result |
|---|---|---|
| What did we expect? | `predict.py` (before the main run) | `predictions.csv` |
| How often do the notes raise a false alarm? | `run.py healthy` | `healthy.csv`, `learned.csv` |
| How big must damage be before the notes show it? | `run.py damage 0 3` (also 1 3, 2 3), `run.py piece 0 3` | `damage_*.csv`, `piece_*.csv` |
| What does a full count see? How many missing rows go unnoticed? | `count.py 0`, `1`, `2` | `count_*.csv`, `arrived.csv` |
| Does yesterday's copy show a swap? | `beside.py` | `beside.csv` |
| How long does each look take, and how much does it read? | `timing.py` with one of six words | `time.csv`, `simple.csv`, ... |
| A finer sample? Notes that were not refreshed? | `side.py`, `timing.py columns` | `side.csv`, `questions.csv` |
| Would the notes have seen what people really got wrong? | `changes.py`, then `football.py` | `changes.csv`, `football.csv` |
| Does an outside source help? | `outside.py` | `outside.csv` |

Two scripts need other people's data:

```bash
pip install -r requirements.txt
git clone https://github.com/martj42/international_results
python changes.py international_results                                 # writes changes.csv, about 40 seconds
FOOTBALL=international_results/results.csv python football.py
TVMAZE=folder python outside.py                                        # pages of api.tvmaze.com/shows?page=N saved as tv_N.json
```

Then, without a database:

| Script | Makes |
|---|---|
| `read.py` | `found.csv`, `week.csv`, `summary.csv` |
| `limits.py` | `limits.csv`, and how much the result depends on one draw of 200 looks: `relearn.csv`, `arrived_seen.csv` |
| `figures.py en` | the charts |

Six things to know before reading the numbers:

- Every damage was made in ten copies and each copy was looked at ten times. The intervals in `found.csv` are over the copies only.
- The first run of the damage in one piece also hit cells that were already empty and was smaller than it said. It was repeated; the old lines still stand in `damage_*.csv` and `read.py` leaves them out.
- The healthy range was learned again before that repeat and before `arrived.csv`. Their `signs` and `seen` columns use the later range. `limits.py` judges them by the first one, which moves 75 to 78 of 100 for the minutes at 1 percent. For missing rows it matters more: 9,000 were noticed 23 times in 100 by the later range and 58 times by the first.
- `changes.csv` holds what changed in 277 versions of the football table: 16,352 cells, each with its kind, and 796 removed rows. The sorting was done with the help of an AI tool, in two separate passes that agreed in 149 of 150 cases. That is agreement of a tool with itself, not a check by a person.
- `learned.csv` has three sets of 200 looks at the healthy table: the first learning, the looks of `healthy.csv`, and the second learning. The third was copied from `look.note` by hand.
- The comparison was timed twice: 25 s with one process in `time.csv`; 11 s with three and 43 s with one in `beside_time.csv`. I did not find out why the two differ. `weeks.csv` holds how much the film table moved in two ordinary weeks, the source of the limits in `count.py`.
