create schema if not exists private;
create or replace function private.device_id() returns text
language sql stable security invoker set search_path = '' as $$
 select case when token ~ '^[0-9a-f]{64}$' then encode(sha256(convert_to(token, 'UTF8')), 'hex') end
 from (select current_setting('request.headers', true)::json ->> 'x-workspace-token' as token) h
$$;
revoke all on function private.device_id() from public;
grant usage on schema private to anon;
grant execute on function private.device_id() to anon;
create table public.work_items (
 id uuid primary key default gen_random_uuid(),
 owner_key text not null default private.device_id(),
 app text not null check(app in ('deskly','jobs')),
 title text not null check(length(trim(title)) between 1 and 140),
 state text not null,
 priority text not null check(priority in ('Low','Medium','High','Urgent')),
 notes text not null default '' check(length(notes)<=2500),
 revision integer not null default 1 check(revision>0),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 check((app='deskly' and state in ('Open','In progress','Waiting','Resolved','Closed')) or
       (app='jobs' and state in ('Saved','Applied','Interview','Offer','Closed')))
);
create index work_items_owner on public.work_items(owner_key,app,updated_at desc);
alter table public.work_items enable row level security;
revoke all on public.work_items from public,anon,authenticated;
grant select, delete on public.work_items to anon;
grant insert(app,title,state,priority,notes), update(state,priority,notes,title) on public.work_items to anon;
create policy own_device on public.work_items for all to anon
 using (owner_key=(select private.device_id())) with check (owner_key=(select private.device_id()));
create or replace function private.touch_item() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
 new.updated_at=now();
 new.revision=old.revision+1;
 return new;
end $$;
create trigger update_revision before update on public.work_items for each row execute function private.touch_item();
