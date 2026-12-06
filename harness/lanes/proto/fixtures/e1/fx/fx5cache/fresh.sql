create sequence items_id_seq cache 10;
create table items (id int primary key default nextval('items_id_seq'), owner text not null);
