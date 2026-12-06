create table t (id int primary key, v text);
create table u (id int, v text);
create function t_copy() returns trigger language plpgsql as $f$ begin insert into u values (old.id, old.v); return old; end $f$;
create trigger t_del after delete on t for each row execute function t_copy();
