insert into items values (2, 'b');
update items set owner = 'bb' where id = 2 returning *;
select case when (select owner from items where id = 2) = 'bb' then 'RESULT B PASS' else 'RESULT B FAIL' end;
