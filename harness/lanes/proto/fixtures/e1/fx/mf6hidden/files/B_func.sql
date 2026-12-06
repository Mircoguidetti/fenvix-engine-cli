select case when audit_count() = 0 then 'RESULT B_func PASS' else 'RESULT B_func FAIL' end;
