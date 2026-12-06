create extension btree_gist;
create extension citext;
create table bookings (id int primary key, room int not null, during tsrange not null, exclude using gist (room with =, during with &&));
create table users (id int primary key, email text not null);
create unique index users_email_ci on users (lower(email));
create table accounts (id int primary key, email citext not null unique);
create table tokens (id uuid primary key, label text);
