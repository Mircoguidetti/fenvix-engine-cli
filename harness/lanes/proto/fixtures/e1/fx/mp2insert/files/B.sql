insert into users values (2, 'b@x.io');
select case when (select count(*) from users where id = 2) = 1 then 'RESULT B PASS' else 'RESULT B FAIL' end;
