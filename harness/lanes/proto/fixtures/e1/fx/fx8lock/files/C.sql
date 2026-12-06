begin;
lock table ledger in share row exclusive mode;
insert into ledger (id, owner) values (3, 'c');
commit;
select case when count(*) = 1 then 'RESULT C PASS' else 'RESULT C FAIL' end from ledger where owner = 'c';
