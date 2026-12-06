select case when name = 'basic' then 'RESULT C PASS' else 'RESULT C FAIL' end from plans where tenant = 'shared' limit 1;
