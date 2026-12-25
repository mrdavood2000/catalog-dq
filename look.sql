-- How much can we know about a table without looking at it?
--
--   select look.learn('film', '{year,minutes}');   once, while the table is healthy
--   select * from look.tonight('film');            after every load: read only the database's own notes
--   select * from look.full_count('film');         read the whole table once and count
--   select * from look.compare('film', 'film_yesterday', 'id');     row by row with yesterday

-- A name is written as in SQL: 'orders', 'sales.orders', '"Orders"'.
-- Loading this file again starts from nothing: all that was learned is gone, and damage.sql too.
drop schema if exists look cascade;
create schema look;

-- One line for every column and every time we looked.
create table look.note (
    look     bigint,          -- number of the look
    tab      text,
    col      text,
    rows     float8,          -- how many rows the database thinks there are
    empty    float8,          -- share of empty cells
    low      float8,          -- smallest and largest value it knows of (numbers only)
    high     float8,
    common   jsonb,           -- its list of common values, each with its share
    ordered  float8           -- how far the values follow the order of the rows (kept for study, no rule uses it)
);
create sequence look.number;

-- What a healthy table looks like: the edges of everything seen while learning.
create table look.healthy (
    tab text, col text,
    rows_from float8,  rows_to float8,
    empty_from float8, empty_to float8,
    low_from float8,   high_to float8,
    usual jsonb,              -- usual share of every common value
    rare float8,              -- usual share of the last value that still enters the list
    jump_to float8,           -- the biggest jump of a single value
    ordered_from float8, ordered_to float8,
    primary key (tab, col)
);


create function look.is_number(t text, c text) returns boolean language sql stable as $$
    select atttypid::regtype::text in ('smallint', 'integer', 'bigint', 'numeric', 'real', 'double precision')
    from pg_attribute where attrelid = t::regclass and attname = c
$$;


-- Refresh the notes and copy them. ANALYZE reads a sample of 30,000 rows from at most 30,000 pages.
-- The known values stand in two lists, the common ones and the bounds of the histogram; the smallest and
-- largest are found by reading both. In a column with few different values an odd one may be in neither.
create function look.take(t text, cols text[]) returns bigint language plpgsql as $$
declare this_look bigint := nextval('look.number'); here text[];
begin
    select array_agg(c) into here from unnest(cols) c
    where exists (select from pg_attribute where attrelid = t::regclass and attname = c and not attisdropped);
    if here is null then return this_look; end if;
    execute format('analyze %s (%s)', t::regclass, (select string_agg(quote_ident(c), ',') from unnest(here) c));
    insert into look.note
    select this_look, t, s.attname, k.reltuples, s.null_frac,
           (select min(v::float8) from unnest(known) v),
           (select max(v::float8) from unnest(known) v),
           coalesce((select jsonb_object_agg(v, f) from unnest(often, s.most_common_freqs) x(v, f)), '{}'),
           s.correlation
    from pg_stats s
    join pg_class k on k.oid = t::regclass and s.tablename = k.relname
                   and s.schemaname = k.relnamespace::regnamespace::text
    cross join lateral (select s.most_common_vals::text::text[] as often,
                               case when look.is_number(t, s.attname)
                                    then s.most_common_vals::text::text[] || s.histogram_bounds::text::text[] end as known) x
    where s.attname = any (cols) and k.reltuples > 0 and s.inherited = (k.relkind = 'p');
    return this_look;
end $$;


-- Compare one note with the usual shares: the biggest jump of a single value.
create function look.jump(common jsonb, usual jsonb, rare float8) returns float8 language sql immutable as $$
    select max(share::float8 - coalesce((usual ->> value)::float8, rare, 0)) from jsonb_each_text(common) x(value, share)
$$;


-- Look at the healthy table many times. The notes tremble a little each time; remember how far.
create function look.learn(t text, cols text[], times int default 200) returns text language plpgsql as $$
declare first bigint := nextval('look.number');
begin
    for i in 1 .. times loop perform look.take(t, cols); end loop;

    if exists (select from unnest(cols) c where not exists (select from look.note n where n.tab = t and n.col = c and n.look > first)) then
        raise exception 'nothing to learn from %: it is empty, a view, or has no such column', t; end if;
    delete from look.healthy where tab = t and col = any (cols);
    insert into look.healthy
    select t, col, min(rows), max(rows), min(empty), max(empty), min(low), max(high),
           (select jsonb_object_agg(value, share) from
               (select value, avg(share::float8) share from look.note m, jsonb_each_text(m.common) x(value, share)
                where m.tab = t and m.col = n.col and m.look > first group by value) u),
           (select avg(least_share) from
               (select min(share::float8) least_share from look.note m, jsonb_each_text(m.common) x(value, share)
                where m.tab = t and m.col = n.col and m.look > first group by m.look) l),
           null, min(ordered), max(ordered)
    from look.note n where tab = t and look > first group by col;

    update look.healthy h set jump_to =
        (select coalesce(max(look.jump(n.common, h.usual, h.rare)), 0) from look.note n
         where n.tab = t and n.col = h.col and n.look > first)
    where tab = t and col = any (cols);
    return format('%s: %s looks at %s columns', t, times, cardinality(cols));
end $$;


-- The four rules. Anything outside what the healthy table ever showed is an alarm.
create function look.judge(seen look.note, h look.healthy, arrived float8 default 0)
returns table (col text, sign text, usual text, tonight text) language sql immutable as $$
    select seen.col, 'empty cells', format('%s to %s %%', round(100 * h.empty_from::numeric, 2), round(100 * h.empty_to::numeric, 2)),
           round(100 * seen.empty::numeric, 2) || ' %'
    where seen.empty not between h.empty_from and h.empty_to
    union all
    select seen.col, 'out of range', format('%s to %s', h.low_from, h.high_to), format('%s to %s', seen.low, seen.high)
    where seen.low < h.low_from or seen.high > h.high_to
    union all
    select seen.col, 'one value everywhere', 'at most +' || round(100 * h.jump_to::numeric, 2) || ' %',
           '+' || round(100 * look.jump(seen.common, h.usual, h.rare)::numeric, 2) || ' %'
    where look.jump(seen.common, h.usual, h.rare) > h.jump_to
    union all
    select '(rows)', 'not as many as expected', format('%s to %s', h.rows_from + arrived, h.rows_to + arrived), seen.rows::text
    where seen.rows - arrived not between h.rows_from and h.rows_to
$$;


-- Rung 1. "arrived" is how many new rows should have come since the table was learned.
create function look.tonight(t text, arrived float8 default 0)
returns table (col text, sign text, usual text, tonight text) language plpgsql as $$
declare this_look bigint;
begin
    if not exists (select from look.healthy h where h.tab = t) then raise exception 'look.learn(%) comes first', quote_literal(t); end if;
    this_look := look.take(t, (select array_agg(h.col) from look.healthy h where h.tab = t));
    return query
        select distinct j.* from look.note m join look.healthy h using (tab, col), look.judge(m, h, arrived) j
        where m.look = this_look
        union all                                          -- an empty table or a lost column has no notes at all
        select h.col, 'no notes', 'some', 'none' from look.healthy h
        where h.tab = t and not exists (select from look.note m where m.look = this_look and m.col = h.col);
end $$;


-- Rung 2a. The same facts, but counted: the table is read once, for all its learned columns together.
create function look.full_count(t text)
returns table (col text, rows bigint, empty float8, low float8, high float8, most_common text, share float8)
language plpgsql as $$
declare cols text[] := (select array_agg(h.col order by h.col) from look.healthy h where h.tab = t);
begin
    if not exists (select from look.healthy h where h.tab = t) then raise exception 'look.learn(%) comes first', quote_literal(t); end if;
    return query execute format(
        'with cells as (                                   -- how often every value of every column occurs
             select case %s end as col, coalesce(%s) as value, count(*) as n
             from %s group by grouping sets (%s))
         select col, sum(n)::bigint, coalesce(sum(n) filter (where value is null), 0)::float8 / sum(n)::float8,
                min(case when look.is_number(%L, col) then value::float8 end),
                max(case when look.is_number(%5$L, col) then value::float8 end),
                (array_agg(value order by n desc) filter (where value is not null))[1],
                max(n) filter (where value is not null) / sum(n)::float8
         from cells group by col order by col',
        (select string_agg(format('when grouping(%I) = 0 then %L', c, c), ' ') from unnest(cols) c),
        (select string_agg(format('%I::text', c), ', ') from unnest(cols) c), t::regclass,
        (select string_agg(format('(%I)', c), ', ') from unnest(cols) c), t);
end $$;


-- Rung 2b. Put today beside yesterday. This shows that a cell has changed, not that it is wrong.
create function look.compare(today text, yesterday text, key text)
returns table (what text, cells bigint) language plpgsql as $$
declare c text;
begin
    if not exists (select from look.healthy h where h.tab = today) then raise exception 'look.learn(%) comes first', quote_literal(today); end if;
    return query execute format(
        'select ''new rows'', count(*) filter (where y.%3$I is null) from %1$s t full join %2$s y using (%3$I)
         union all select ''rows gone'', count(*) filter (where t.%3$I is null) from %1$s t full join %2$s y using (%3$I)',
        today::regclass, yesterday::regclass, key);
    for c in select h.col from look.healthy h where h.tab = today order by 1 loop
        return query execute format(
            'select %4$L || '' changed'', count(*) from %1$s t join %2$s y using (%3$I) where t.%4$I is distinct from y.%4$I',
            today::regclass, yesterday::regclass, key, c);
    end loop;
end $$;
