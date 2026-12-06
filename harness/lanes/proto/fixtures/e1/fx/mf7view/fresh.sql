create table items (id int primary key, owner text not null);
create view v_items as select * from items;
