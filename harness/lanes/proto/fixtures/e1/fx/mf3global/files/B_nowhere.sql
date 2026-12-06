select case when not exists (select id from events) then 'RESULT B_nowhere PASS' else 'RESULT B_nowhere FAIL' end;
