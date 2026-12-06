create table members2 (id int primary key, email text not null);
create unique index members2_email_ci on members2 (lower(email));
