do $x$
declare n int;
begin
  execute format('select count(*) from %s', 't') into n;
  insert into r values (1, n);
  execute format('delete from %s', 't');
end $x$;
select case when (select v from r where id = 1) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
