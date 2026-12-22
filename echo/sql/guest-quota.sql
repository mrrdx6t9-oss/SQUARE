-- Every guest reservation is atomic across Vercel instances; no chat text or raw IP is recorded.
create table if not exists public.square_guest_quota (
  usage_day date not null,
  bucket text not null check (bucket = 'global' or bucket ~ '^[0-9a-f]{64}$'),
  used integer not null default 0 check (used between 0 and 40),
  next_at timestamptz not null default now(),
  primary key (usage_day, bucket)
);
alter table public.square_guest_quota enable row level security;
revoke all on public.square_guest_quota from public, anon, authenticated;
grant select, insert, update, delete on public.square_guest_quota to service_role;

create or replace function public.square_consume_guest_quota(p_bucket text)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
  today date := (clock_timestamp() at time zone 'UTC')::date;
  current_time_utc timestamptz;
  global_used integer;
  network_used integer;
  available_at timestamptz;
begin
  if p_bucket is null or p_bucket !~ '^[0-9a-f]{64}$' then
    raise exception 'invalid bucket';
  end if;
  perform pg_catalog.pg_advisory_xact_lock(723401958120069421::bigint);
  current_time_utc := clock_timestamp();
  today := (current_time_utc at time zone 'UTC')::date;
  delete from public.square_guest_quota where usage_day < today - 7;
  select used into global_used from public.square_guest_quota where usage_day=today and bucket='global';
  select used into network_used from public.square_guest_quota where usage_day=today and bucket=p_bucket;
  select max(next_at) into available_at from public.square_guest_quota where usage_day>=today-1 and bucket=p_bucket;
  if coalesce(global_used,0)>=40 then
    return jsonb_build_object('allowed',false,'reason','global');
  end if;
  if coalesce(network_used,0)>=4 then
    return jsonb_build_object('allowed',false,'reason','daily');
  end if;
  if available_at is not null and available_at>current_time_utc then
    return jsonb_build_object('allowed',false,'reason','cooldown','retry_after',ceil(extract(epoch from available_at-current_time_utc)));
  end if;
  insert into public.square_guest_quota as q(usage_day,bucket,used,next_at)
    values(today,'global',1,current_time_utc)
    on conflict(usage_day,bucket) do update set used=q.used+1;
  insert into public.square_guest_quota as q(usage_day,bucket,used,next_at)
    values(today,p_bucket,1,current_time_utc+interval '30 seconds')
    on conflict(usage_day,bucket) do update set used=q.used+1,next_at=excluded.next_at;
  return jsonb_build_object('allowed',true,'remaining',3-coalesce(network_used,0));
end;
$$;
revoke all on function public.square_consume_guest_quota(text) from public, anon, authenticated;
grant execute on function public.square_consume_guest_quota(text) to service_role;
