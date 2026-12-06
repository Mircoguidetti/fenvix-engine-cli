select case when (select count(*) from events where 1 = 1) = 0 then 'RESULT B_true PASS' else 'RESULT B_true FAIL' end;
