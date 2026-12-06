select case when (select count(*) from items where owner = 'bob' or owner = 'ann') = 0 then 'RESULT B_or PASS' else 'RESULT B_or FAIL' end;
