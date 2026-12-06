create table p (id int primary key);
create table c (id int primary key, pid int references p(id) on delete restrict);
insert into p values (1);
