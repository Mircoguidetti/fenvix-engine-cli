insert into kv values ('k1', 5) on conflict (k) do update set v = kv.v + 10;
select case when (select v from kv where k = 'k1') = 5 then 'RESULT B PASS' else 'RESULT B FAIL' end;
