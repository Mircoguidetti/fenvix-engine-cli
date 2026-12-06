select case when count(*) = 0 then 'RESULT C_uuid PASS' else 'RESULT C_uuid FAIL' end from tokens where id = 'A0EEBC99-9C0B-4EF8-BB6D-6BB9BD380A11';
