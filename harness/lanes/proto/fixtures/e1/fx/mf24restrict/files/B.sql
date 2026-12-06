delete from p;
select case when (select count(*) from p) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
