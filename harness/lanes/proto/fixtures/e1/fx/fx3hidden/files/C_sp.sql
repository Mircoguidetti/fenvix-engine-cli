select case when count(*) = 0 then 'RESULT C_sp PASS' else 'RESULT C_sp FAIL' end from items;
