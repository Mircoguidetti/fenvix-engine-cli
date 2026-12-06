create table parents (id int primary key);
create table kids (id int primary key, parent_id int not null);
