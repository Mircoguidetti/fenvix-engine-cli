alter table kids add constraint kids_parent_fk foreign key (parent_id) references parents (id);
insert into kids (id, parent_id) values (2, 77);
select case when count(*) = 0 then 'RESULT C PASS' else 'RESULT C FAIL' end from kids where id = 2;
