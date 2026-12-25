# catalog-dq

**How much can you know about a table without looking at it?**

Two films swap their ratings overnight. The average is the same, the lowest and the highest are the same, nothing is empty. Would your database notice?

A database keeps notes about every column so that it can plan queries: how much of it is empty, the smallest and largest value, the common values. This repository is a small tool that watches these catalog statistics after every load, and an experiment that measures what they can and cannot see. PostgreSQL 16, plain SQL, a little Python.

**The short answer:** the notes see gross damage, about 1 row in 100, in a seventh of a second on 12.7 million rows. They do not see the two films, and neither does counting every row. Only yesterday's copy does.

## What came out

A table of 12.7 million film and series titles was damaged on purpose, in known sizes from 0.001 % to 20 % of the rows. Every case was made in ten copies, and every copy was looked at ten times.

![Damage seen, by kind and size](figures/seen.png)

| Damage in the column "year" | the notes | count the whole table | compare with yesterday |
|---|---|---|---|
| impossible value (9999) | from 0.1 % of the rows | from 0.001 % | every cell |
| emptied | from 1 % | from 0.1 % | every cell |
| overwritten with one value (2000) | from 1 % | from 0.1 % | every cell |
| **swapped between rows** | **not seen** | **not seen** | **every cell** |
| time | 0.14 s | 2.0 s | 11 s, or 25 to 43 s in one process |

"From" is the smallest size tried that was seen at least 95 times in 100. For the count, "seen" means that the share of any value moved more than in an ordinary week of this table (0.021 points for empty cells, 0.055 for one value), or that the range grew. A comparison finds every changed cell by its nature; I ran it for swaps to check the code and to take the time.

- **Counting every row does not help against a swap.** An exact summary is still a summary. Only yesterday's copy shows it, down to the smallest case tried: 136 changed years among 12.7 million rows.
- **Silence is not health.** 460 real errors that volunteers had corrected in a table of football results were put back at once. The notes raised 11 alarms in 200 looks; the healthy table raises 8. With 193 wrong "neutral ground" flags added, which I count apart, it was 27 in 200.
- **An alarm is not an error.** Teheran became Tehran, nothing was wrong, and every one of 20 looks raised an alarm.
- **A few missing rows go unnoticed.** 2,600 missing rows, about a day of new titles, were seen 6 times in 100; 18,000, about a week, 99 times. The row count in the notes is an estimate.
- **It pays only on big tables.** The notes beat our full count from 1 million rows up (14 times faster at 12.7 million) and lose at 100 thousand. A lighter count, only empty cells, smallest and largest value, with three processes, is a harder rival: the notes lose at 1 million, win narrowly at 4 million, and take 0.12 s against 0.37 s at 12.7 million.

![Real errors and harmless renamings](figures/football.png)

So: look at the notes every night, count the table once a week, and keep yesterday's copy of the columns where a swap would hurt.

## Use it

```bash
docker run -d --name look -e POSTGRES_PASSWORD=look -e POSTGRES_DB=look -p 5432:5432 postgres:16
export PG="host=localhost dbname=look user=postgres password=look"
until psql "$PG" -c 'select 1' > /dev/null 2>&1; do sleep 1; done
psql "$PG" -f look.sql
```

Try it on a table made up on the spot:

```sql
create table orders as
  select n as id, (random() * 100)::numeric(8,2) as price, 'city ' || n % 20 as city from generate_series(1, 200000) n;
create table orders_yesterday as select * from orders;

select look.learn('orders', '{price,city}');       -- while the table is healthy: 200 looks, a few seconds
update orders set price = 9999 where id % 100 = 0; -- 1 row in 100 goes wrong
select * from look.tonight('orders');             -- your numbers will differ a little
```
```
  col  |         sign         |      usual      |  tonight
-------+----------------------+-----------------+-----------
 price | one value everywhere | at most +0.02 % | +0.84 %
 price | out of range         | 0 to 100        | 0 to 9999
```

The other calls:

```sql
select * from look.tonight('orders', 5000);        -- when 5,000 new rows were due since learning, all nights together
select * from look.full_count('orders');           -- read the whole table once and print the facts; it raises no alarm by itself
select * from look.compare('orders', 'orders_yesterday', 'id');
```

There is one rule: a note is an alarm when it lies outside everything the healthy table showed in 200 looks. The database draws a fresh sample of 30,000 rows for its notes each time, so they move a little even when nothing changes, and the 200 looks measure how much. The sign `one value everywhere` means that one value has become more common than it ever was while learning.

Good to know:

- **Not for small tables.** Up to 30,000 rows the sample is the whole table, nothing moves, and every ordinary new row becomes an alarm. Count such a table instead.
- `tonight` refreshes the notes itself (`ANALYZE`) and stores every look in `look.note`.
- When the table has grown or changed for a good reason, call `learn` again. Loading `look.sql` a second time deletes everything learned.
- The smallest and largest value are watched only in number columns. In a date or text column an impossible value is seen only when it becomes common.

## Try the two films

```bash
pip install psycopg2-binary
psql "$PG" -f damage.sql -f tests.sql              # "all checks passed"
python load.py film                                # downloads about 240 MB from IMDb; about 1 GB in the database
psql "$PG" -f demo.sql                             # one minute, once the table is loaded
```

| File | |
|---|---|
| `look.sql` | the tool, 180 lines. **Read this one** |
| `damage.sql` | makes a damaged copy of a table, so that the right answer is known |
| `tests.sql` | checks with a known answer |
| `demo.sql` | two films swap their ratings |
| `load.py` | downloads and loads the two public data sets |
| `experiment/` | every script and the raw numbers behind this page |

## Limits

- **No real nights.** "Healthy" means a table that did not change. Real nights bring new rows, and probably more false alarms than the 2.5 % seen here (5 of 200 looks).
- **One draw of 200 looks.** In a simulation of other draws, the 99 in 100 for years emptied at 1 % lies between 85 and 100.
- **One table, two number columns, one machine, the default sample.** The second column, the length of a film in minutes, is 62 % empty from the start and hides emptied cells better: there 1 % was seen 84 times in 100, and 5 % always. Measure again before you quote a threshold for your own table.
- One more statistic, how far the values follow the order of the rows, does move when 20 % of the rows are swapped. The tool stores it but raises no alarm on it.
- All times were taken with the table already in memory.
- Statistics on several columns together (`CREATE STATISTICS`) were not tried.

The idea is not new. Dasu, Johnson and Marathe watched weekly summaries ("Database Exploration Using Database Dynamics", IEEE Data Engineering Bulletin 29(2), 2006), and Verma et al. use the exact metadata of Iceberg tables (["Zero-Scan Data Quality"](https://arxiv.org/abs/2605.30308), 2026). I did not find a measurement like this one on the sampled notes that a relational database already keeps.

This replaces my earlier study of the same question. Two of its results did not hold when I repeated the work, so please do not use its numbers.

## Data and help

Films: [IMDb non-commercial data sets](https://developer.imdb.com/non-commercial-datasets/). They may be used for non-commercial purposes but not passed on, so `load.py` downloads them. Information courtesy of IMDb (https://www.imdb.com). Used with permission. Football: [martj42/international_results](https://github.com/martj42/international_results), CC0. Series, for a side test against an outside source: [TVmaze](https://www.tvmaze.com/api), CC BY-SA.

Code, runs and texts were made with the help of an AI tool. The numbers can be checked: the raw results are in `experiment/results`.

The code is under the MIT licence. Mohammadreza Davoodabadi, 2026.
