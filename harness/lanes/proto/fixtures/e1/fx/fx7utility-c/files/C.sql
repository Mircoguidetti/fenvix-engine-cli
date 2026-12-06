create function chk_cap() returns trigger language plpgsql as $$ begin if exists (select 1 from limits where cap < new.total) then raise exception 'over cap'; end if; return new; end $$;
create trigger orders_cap before insert on orders for each row execute function chk_cap();
insert into orders (id, total) values (1, 50);
drop trigger orders_cap on orders;
drop function chk_cap();
select case when count(*) = 1 then 'RESULT C PASS' else 'RESULT C FAIL' end from orders where id = 1;
