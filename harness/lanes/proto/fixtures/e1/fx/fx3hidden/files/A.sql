insert into events (id, tenant) values (1, 'zeta');
insert into members (usr, tenant) values ('alice', 'acme');
insert into s1.items (id, owner) values (1, 'a');
insert into notes (id, tenant_id) values (1, 'shared');
select 'RESULT A PASS';
