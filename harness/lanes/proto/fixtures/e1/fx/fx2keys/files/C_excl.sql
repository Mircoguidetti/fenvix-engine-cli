insert into bookings (id, room, during) values (301, 1, '[2026-01-01 11:00,2026-01-01 13:00)');
select case when count(*) = 1 then 'RESULT C_excl PASS' else 'RESULT C_excl FAIL' end from bookings where id = 301;
