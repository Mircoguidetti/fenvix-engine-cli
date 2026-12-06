delete from tenants where id = 'shared';
select case when count(*) = 0 then 'RESULT C_fk PASS' else 'RESULT C_fk FAIL' end from tenants where id = 'shared';
