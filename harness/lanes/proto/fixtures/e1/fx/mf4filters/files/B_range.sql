select case when (select count(*) from items where id > 0) = 0 then 'RESULT B_range PASS' else 'RESULT B_range FAIL' end;
