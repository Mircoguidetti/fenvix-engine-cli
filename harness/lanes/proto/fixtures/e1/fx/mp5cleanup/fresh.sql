create table tenants (id text primary key, name text not null);
create table applications (id text primary key, tenant_id text not null references tenants(id), name text not null);
create table audit_noise (id serial primary key, x text);
