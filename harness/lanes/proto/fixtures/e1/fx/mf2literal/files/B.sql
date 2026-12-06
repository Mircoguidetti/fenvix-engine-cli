select case when (select count(*) from docs where tenant_id = 'tenant-1') = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
