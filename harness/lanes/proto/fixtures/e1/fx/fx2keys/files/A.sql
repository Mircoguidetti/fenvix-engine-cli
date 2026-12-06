insert into bookings (id, room, during) values (101, 1, '[2026-01-01 10:00,2026-01-01 12:00)');
insert into users (id, email) values (101, 'Bob@x.io');
insert into accounts (id, email) values (101, 'Ann@x.io');
insert into tokens (id, label) values ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', 'a');
select 'RESULT A PASS';
