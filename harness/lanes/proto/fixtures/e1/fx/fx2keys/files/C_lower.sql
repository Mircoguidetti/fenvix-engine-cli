insert into users (id, email) values (302, 'bob@x.io');
select case when count(*) = 1 then 'RESULT C_lower PASS' else 'RESULT C_lower FAIL' end from users where id = 302;
