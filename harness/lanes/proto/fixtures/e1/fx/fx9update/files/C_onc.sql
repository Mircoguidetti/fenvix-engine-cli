insert into members2 (id, email) values (303, 'BOB@x.io') on conflict do nothing;
select case when count(*) = 1 then 'RESULT C_onc PASS' else 'RESULT C_onc FAIL' end from members2 where id = 303;
