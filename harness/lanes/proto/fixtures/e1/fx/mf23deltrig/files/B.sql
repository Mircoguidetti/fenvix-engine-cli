delete from t;
select case when (select count(*) from u) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
