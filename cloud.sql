-- Run once in a dedicated Supabase project.
begin;
create table public.rolelens_vaults (
  owner uuid primary key references auth.users(id) on delete cascade,
  vault jsonb not null
);
alter table public.rolelens_vaults enable row level security;
-- Clear pre-existing default grants before granting row operations.
revoke all on public.rolelens_vaults from anon, authenticated, public;
grant select, insert, update, delete on public.rolelens_vaults to authenticated;
create policy own_vault on public.rolelens_vaults for all to authenticated
  using (auth.uid() = owner) with check (auth.uid() = owner);
commit;
