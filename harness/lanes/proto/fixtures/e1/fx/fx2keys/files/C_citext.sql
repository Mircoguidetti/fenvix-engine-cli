select case when count(*) = 0 then 'RESULT C_citext PASS' else 'RESULT C_citext FAIL' end from accounts where email = 'ann@x.io';
