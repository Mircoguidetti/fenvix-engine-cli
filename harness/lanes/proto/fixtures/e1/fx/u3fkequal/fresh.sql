create extension if not exists citext;
create table parents (code citext primary key);
create table children (id int primary key, code citext not null references parents(code));
