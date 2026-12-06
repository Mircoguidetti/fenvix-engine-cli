insert into members2 (id, email) values (302, 'carol@x.io');
update members2 set email = 'dan@x.io' where id = 302;
select case when count(*) = 0 then 'RESULT C_upd PASS' else 'RESULT C_upd FAIL' end from members2 where id = 302 and email = 'carol@x.io';
