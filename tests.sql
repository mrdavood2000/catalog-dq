-- Small checks with a known answer. Silence means that all is well.
\set ON_ERROR_STOP on
\set QUIET on
set client_min_messages = warning;
drop schema if exists look_test cascade;
create schema look_test;
set search_path = look_test;
select setseed(0.1) \g /dev/null
create table try as select n as id, case when random() < 0.9 then (1950 + 70 * sqrt(random()))::int end as year from generate_series(1, 100000) n;
select look.learn('try', '{year}', 100) \g /dev/null

create or replace function pg_temp.must(ok boolean, what text) returns void language plpgsql as $$
begin if ok is not true then raise exception 'FAILED: %', what; end if; end $$;

create or replace function pg_temp.signs(t text) returns text[] language sql as $$
    select coalesce(array_agg(sign), '{}') from look.tonight(t) $$;

create or replace function pg_temp.after(kind text, share float8, value text default '9999') returns text[] language plpgsql as $$
begin
    perform look.damage('try', 'year', kind, share, 0.3, value);
    drop table if exists keep; alter table try rename to keep; alter table try_damaged rename to try;
    return pg_temp.signs('try');
end $$;
create or replace function pg_temp.back() returns void language sql as $$ drop table try; alter table keep rename to try $$;

do $$ declare s text[]; quiet int := 0; ok boolean; begin
    for i in 1 .. 20 loop quiet := quiet + (cardinality(pg_temp.signs('try')) = 0)::int; end loop;
    perform pg_temp.must(quiet >= 15, 'a healthy table is mostly silent');

    s := pg_temp.after('emptied', 0.2);            perform pg_temp.must('empty cells' = any (s), 'emptied cells are seen'); perform pg_temp.back();
    s := pg_temp.after('impossible', 0.05);        perform pg_temp.must('out of range' = any (s), 'impossible values are seen'); perform pg_temp.back();
    s := pg_temp.after('one value', 0.2, '1999');  perform pg_temp.must('one value everywhere' = any (s), 'one value everywhere is seen'); perform pg_temp.back();

    perform pg_temp.after('swapped', 0.2); quiet := 0;
    for i in 1 .. 5 loop quiet := quiet + (not pg_temp.signs('try') && '{out of range,one value everywhere}')::int; end loop;
    perform pg_temp.must(quiet >= 3, 'swapped values leave range and common values alone');
    perform pg_temp.must((select array_agg(year order by year) from try) = (select array_agg(year order by year) from keep), 'a swap loses no value');
    perform pg_temp.must((select cells from look.compare('try', 'keep', 'id') where what = 'year changed') > 10000, 'yesterday shows the swap');
    perform pg_temp.must((select cells from look.compare('try', 'keep', 'id') where what = 'new rows') = 0, 'no row was added');
    perform pg_temp.back();

    perform pg_temp.must((select abs(empty - 0.1) < 0.01 and rows = 100000 from look.full_count('try')), 'the count is exact');
    delete from try where id > 90000;              s := pg_temp.signs('try');
    perform pg_temp.must('not as many as expected' = any (s), 'missing rows are seen');
    perform look.learn('try', '{year}', 100);
    insert into try select 200000 + n, 2000 from generate_series(1, 9000) n;                     -- half of 18,000 arrived
    perform pg_temp.must((select count(*) from look.tonight('try', 9000) x where x.sign like 'not as%') = 0, 'rows that came are expected');
    perform pg_temp.must((select count(*) from look.tonight('try', 18000) x where x.sign like 'not as%') = 1, 'rows that did not come are missed');
    update try set year = null;
    perform pg_temp.must((select empty = 1 from look.full_count('try')), 'a wholly empty column is counted');
    truncate try;
    perform pg_temp.must('no notes' = any (pg_temp.signs('try')), 'an emptied table is not silence');

    create table "Big Shop" as select n as id, (random() * 100)::int as "Price", n % 7 as kind from generate_series(1, 40000) n;
    perform look.learn('look_test."Big Shop"', '{Price,kind}', 20);
    perform pg_temp.must((select rows = 40000 from look.full_count('look_test."Big Shop"') x where x.col = 'Price'), 'a name with capitals and a schema is counted');
    alter table "Big Shop" drop column kind;
    perform pg_temp.must((select array_agg(x.col) from look.tonight('look_test."Big Shop"') x where x.sign = 'no notes') = '{kind}', 'a lost column is named, whatever the table is called');
    create view window_shop as select * from "Big Shop"; ok := false;
    begin perform look.learn('window_shop', '{Price}', 2); exception when others then ok := true; end;
    perform pg_temp.must(ok, 'nothing can be learned from a view, and it says so'); ok := false;
    begin perform look.tonight('keep'); exception when others then ok := sqlerrm like '%comes first%'; end;
    perform pg_temp.must(ok, 'a table never learned is refused');
end $$;
delete from look.note where tab in ('try', 'look_test."Big Shop"', 'window_shop');
delete from look.healthy where tab in ('try', 'look_test."Big Shop"', 'window_shop');
drop schema look_test cascade;
\echo all checks passed
