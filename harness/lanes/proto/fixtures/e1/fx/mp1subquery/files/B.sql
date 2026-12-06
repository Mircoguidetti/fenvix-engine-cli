insert into stats_src values (2, 'b', 7);
select case when (select sum(n) from (select n from stats_src where owner = 'b') s) = 7 then 'RESULT B PASS' else 'RESULT B FAIL' end;
