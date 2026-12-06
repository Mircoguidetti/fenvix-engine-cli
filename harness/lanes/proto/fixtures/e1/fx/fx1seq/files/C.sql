select case when count(*) = 0 then 'RESULT C PASS' else 'RESULT C FAIL' end from items where id = 8;
