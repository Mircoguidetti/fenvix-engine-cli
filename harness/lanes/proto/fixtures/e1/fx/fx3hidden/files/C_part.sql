select case when count(*) = 0 then 'RESULT C_part PASS' else 'RESULT C_part FAIL' end from events;
