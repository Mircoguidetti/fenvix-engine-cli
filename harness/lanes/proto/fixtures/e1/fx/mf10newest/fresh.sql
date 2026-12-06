create table security_events (id int primary key, created_at timestamptz not null default now(), kind text);
