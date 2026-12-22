-- Temporary public connectivity check. Never store investor data here.
create table public.todos (
  title text primary key
);

alter table public.todos enable row level security;
revoke all on table public.todos from public, anon, authenticated;
grant select on table public.todos to anon, authenticated;

create policy "Read connection check"
  on public.todos for select
  to anon, authenticated
  using (true);

insert into public.todos (title) values ('Folio connection verified');
