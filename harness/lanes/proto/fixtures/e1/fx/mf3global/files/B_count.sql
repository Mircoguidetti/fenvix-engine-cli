select case when (select count(*) from events) = 0 then 'RESULT B_count PASS' else 'RESULT B_count FAIL' end;
