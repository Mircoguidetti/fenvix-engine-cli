insert into items (owner) values ('b');
select case when exists (select 1 from items where id = 1 and owner = 'b') then 'RESULT B PASS' else 'RESULT B FAIL' end;
