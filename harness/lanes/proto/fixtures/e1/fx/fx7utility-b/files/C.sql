create unique index users2_email on users2 (email);
insert into users2 (id, email) values (3, 'own@x.io');
insert into users2 (id, email) values (4, 'own@x.io');
select case when count(*) = 0 then 'RESULT C PASS' else 'RESULT C FAIL' end from users2 where id = 4;
