-- One minute: two films swap their ratings, on a table of every film that has one.
\set ON_ERROR_STOP on
\pset footer off
drop table if exists shelf, shelf_yesterday, shelf_damaged;
create table shelf as select * from film where kind = 'movie' and rating is not null and year is not null;
create table shelf_yesterday as select * from shelf;

\echo '1. Look at the healthy table 200 times'
select look.learn('shelf', '{year,rating}');

\echo '2. The ratings of two films are swapped. What do the notes say?'
update shelf a set rating = b.rating from shelf b                          -- A Separation and Cars 2
where (a.id, b.id) in (('tt1832382', 'tt1216475'), ('tt1216475', 'tt1832382'));
select * from look.tonight('shelf');

\echo '3. And row by row with yesterday?'
select * from look.compare('shelf', 'shelf_yesterday', 'id');

\echo '4. One year in a thousand becomes 9999. What do the notes say?'
select look.damage('shelf', 'year', 'impossible', 0.001) as rows_hit;
drop table shelf; alter table shelf_damaged rename to shelf;
select * from look.tonight('shelf');
