create table audit (id int primary key, x text);
create table t2 (id int primary key, n int);
create function audit_count() returns int language sql as $$ select count(*)::int from audit $$;
create function t2_fill() returns trigger language plpgsql as $$ begin new.n := (select count(*) from audit); return new; end $$;
create trigger t2_fill before insert on t2 for each row execute function t2_fill();
