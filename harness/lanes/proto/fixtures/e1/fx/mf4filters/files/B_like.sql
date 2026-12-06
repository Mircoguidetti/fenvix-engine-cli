select case when (select count(*) from items where owner like 'a%') = 0 then 'RESULT B_like PASS' else 'RESULT B_like FAIL' end;
