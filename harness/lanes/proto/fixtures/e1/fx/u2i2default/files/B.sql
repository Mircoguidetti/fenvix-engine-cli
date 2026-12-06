insert into items (owner) values ('b');
select case when (select count(*) from items where owner = 'b') = 1 then 'RESULT B PASS' else 'RESULT B FAIL' end;
