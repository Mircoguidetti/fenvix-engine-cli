create table parents (id int primary key);
create table children (id int primary key, parent_id int not null references parents(id));
