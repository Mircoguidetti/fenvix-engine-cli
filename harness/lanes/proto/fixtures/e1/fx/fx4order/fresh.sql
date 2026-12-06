create table plans (id int primary key, tenant text not null, name text not null);
insert into plans values (1, 'shared', 'basic'), (2, 'shared', 'pro');
