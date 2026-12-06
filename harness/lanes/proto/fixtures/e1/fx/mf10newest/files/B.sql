select case when (select count(*) from (select * from security_events order by created_at desc limit 100) s) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
