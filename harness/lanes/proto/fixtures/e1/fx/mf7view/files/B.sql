select case when (select count(*) from v_items where id = 1) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
