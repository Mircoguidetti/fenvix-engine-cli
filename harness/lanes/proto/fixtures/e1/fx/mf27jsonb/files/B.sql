insert into docs values (2, 'b', '{}');
select case when (select count(*) from docs where id = 2) = 1 then 'RESULT B PASS' else 'RESULT B FAIL' end;
