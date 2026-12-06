insert into t2 (id) values (1);
select case when (select n from t2 where id = 1) = 0 then 'RESULT B_trig PASS' else 'RESULT B_trig FAIL' end;
