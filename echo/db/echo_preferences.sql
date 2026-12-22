create table public.echo_preferences (
 user_id uuid primary key references auth.users(id) on delete cascade,
 companion text not null check (companion in ('boy','girl')),
 updated_at timestamptz not null default now()
);
alter table public.echo_preferences enable row level security;
revoke all on public.echo_preferences from anon;
grant select, insert, update on public.echo_preferences to authenticated;
create policy "read own preferences" on public.echo_preferences for select to authenticated using ((select auth.uid())=user_id);
create policy "insert own preferences" on public.echo_preferences for insert to authenticated with check ((select auth.uid())=user_id);
create policy "update own preferences" on public.echo_preferences for update to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
