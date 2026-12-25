-- Make a damaged copy of a table in a known way, so that the right answer is known.
--   select look.damage('film', 'year', 'emptied', 0.01);
-- makes film_damaged, in which 1 row in 100 has lost its year, and says how many cells were really changed.
-- Only filled cells are hit; the share is a share of all rows, so that it means the same for every damage.
-- A big table is normally read from wherever the last reader stopped; that is switched off here,
-- because otherwise the same seed would hit other rows.

create or replace function look.damage(t text, damaged text, kind text, share float8,
                                       seed float8 default 0.5, value text default '9999')
returns bigint language plpgsql set synchronize_seqscans = off as $$
declare columns text; new_value text; hits bigint; filled float8;
begin
    perform setseed(seed);
    if (select relkind <> 'r' or relhassubclass from pg_class where oid = t::regclass) then raise exception '% is not a plain table', t; end if;
    if octet_length(t || '_damaged') > 63 then raise exception 'the name % is too long for a damaged copy', t; end if;
    new_value := case kind
        when 'emptied'    then 'null'
        when 'impossible' then quote_literal(value)       -- a value that cannot be
        when 'one value'  then quote_literal(value)       -- an ordinary value, written everywhere
        when 'swapped'    then 'h.other' end;             -- the value of another damaged row
    if new_value is null then raise exception 'unknown damage: %', kind; end if;

    execute format('select count(%I)::float8 / nullif(count(*), 0) from %I', damaged, t) into filled;
    if filled is null or share > filled then raise exception 'only % of the rows have a value to damage', filled; end if;
    drop table if exists pg_temp.hit;
    execute format('create temp table hit as select ctid as place, %1$I as own, null::text as other,
                    row_number() over (order by random()) as n from %2$I
                    where %1$I is not null and random() < %3$s', damaged, t, share / filled);
    get diagnostics hits = row_count;
    update hit set other = b.own from hit b where b.n = hit.n % hits + 1;                  -- in a ring

    select string_agg(case when attname = damaged
               then format('case when h.place is null then t.%1$I else (%2$s)::%3$s end as %1$I',
                           attname, new_value, format_type(atttypid, atttypmod))
               else format('t.%I', attname) end, ', ' order by attnum) into columns
    from pg_attribute where attrelid = t::regclass and attnum > 0 and not attisdropped;

    execute format('drop table if exists %I', t || '_damaged');
    execute format('create table %I with (autovacuum_enabled = off) as select %s from %I t left join hit h on h.place = t.ctid order by t.ctid',
                   t || '_damaged', columns, t);
    if kind = 'swapped' then delete from hit where own::text = other; else
        execute format('delete from hit where own = %s', new_value); end if;
    return (select count(*) from hit);
end $$;


-- Part of a load did not arrive: a copy without its last rows.
create or replace function look.hold_back(t text, missing bigint) returns void language plpgsql as $$
begin
    if octet_length(t || '_damaged') > 63 then raise exception 'the name % is too long for a damaged copy', t; end if;
    execute format('drop table if exists %I', t || '_damaged');
    execute format('create table %I with (autovacuum_enabled = off) as
                    select * from %I order by ctid limit (select count(*) - %s from %2$I)', t || '_damaged', t, missing);
end $$;
