-- SQUARE 5.6: a user's private conversation with their chosen Echo.
create table public.echo_chat_turns (
 id uuid primary key default gen_random_uuid(),
 user_id uuid not null references auth.users(id) on delete cascade,
 companion text not null check (companion in ('boy','girl')),
 prompt text not null check(char_length(btrim(prompt)) between 1 and 2000),
 reply text not null check(char_length(btrim(reply)) between 1 and 1000),
 route text not null check(route in ('local','google','chatgpt')),
 created_at timestamptz not null default now()
);
create index echo_chat_turns_owner_companion_date_idx on public.echo_chat_turns (user_id, companion, created_at desc, id desc);
alter table public.echo_chat_turns enable row level security;
revoke all on public.echo_chat_turns from public, anon, authenticated;
grant select, insert, delete on public.echo_chat_turns to authenticated;
create policy "read own chat turns" on public.echo_chat_turns for select to authenticated using ((select auth.uid()) = user_id);
create policy "insert own chat turns" on public.echo_chat_turns for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "delete own chat turns" on public.echo_chat_turns for delete to authenticated using ((select auth.uid()) = user_id);
