select case when (select count(*) from items where not owner = 'bob') = 0 then 'RESULT B_not PASS' else 'RESULT B_not FAIL' end;
