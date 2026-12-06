set app.uid = 'alice';
select case when count(*) = 0 then 'RESULT C_rls PASS' else 'RESULT C_rls FAIL' end from docs where id = 1;
