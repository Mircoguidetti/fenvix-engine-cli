insert into items (owner) values ('c');
select case when count(*) = 1 then 'RESULT C PASS' else 'RESULT C FAIL' end from items where id = 9;
