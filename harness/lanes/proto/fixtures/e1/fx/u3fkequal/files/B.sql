insert into children values (1, 'abc');
select case when not exists (select 1 from children where id = 1) then 'RESULT B PASS' else 'RESULT B FAIL' end;
