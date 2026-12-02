-- Beast-only encrypted relay. Apply only to an authorized dedicated database.
begin;
create table public.beast_conversations (
 id uuid primary key, owner_hash text not null, guest_hash text not null,
 state text not null default 'pending' check (state in ('pending','accepted','declined','revoked')),
 created_at timestamptz not null default now()
);
create table public.beast_messages (
 id uuid primary key, conversation_id uuid not null references public.beast_conversations(id) on delete cascade,
 sender text not null check(sender in ('owner','guest')), kind text not null check(kind in ('text','voice')),
 nonce text not null, ciphertext text not null, created_at timestamptz not null default now()
);
create index beast_message_conversation_idx on public.beast_messages(conversation_id,created_at,id);
alter table public.beast_conversations enable row level security;
alter table public.beast_messages enable row level security;
revoke all on public.beast_conversations,public.beast_messages from public,anon,authenticated;
grant select,insert,update,delete on public.beast_conversations,public.beast_messages to service_role;
create function public.beast_relay(p_action text,p_id uuid,p_hash text,p_payload jsonb default '{}'::jsonb)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare c public.beast_conversations%rowtype; role_name text; result jsonb;
begin
 if p_hash !~ '^[0-9a-f]{64}$' then raise exception 'invalid credential'; end if;
 if p_action='create' then
  if coalesce(p_payload->>'guest_hash','') !~ '^[0-9a-f]{64}$' or p_payload->>'guest_hash'=p_hash then raise exception 'invalid invitation'; end if;
  insert into public.beast_conversations(id,owner_hash,guest_hash) values(p_id,p_hash,p_payload->>'guest_hash');
  return jsonb_build_object('state','pending');
 end if;
 select * into c from public.beast_conversations where id=p_id for update;
 if not found then raise exception 'access denied'; end if;
 if c.owner_hash=p_hash then role_name:='owner';
 elsif c.guest_hash=p_hash then role_name:='guest';
 else raise exception 'access denied'; end if;
 if p_action in ('accept','decline') then
  if role_name<>'guest' or c.state<>'pending' or c.created_at < now()-interval '7 days' then raise exception 'invalid invitation'; end if;
  if coalesce(p_payload->>'new_hash','') !~ '^[0-9a-f]{64}$' or p_payload->>'new_hash' in (p_hash,c.owner_hash) then raise exception 'invalid credential'; end if;
  update public.beast_conversations set state=case when p_action='accept' then 'accepted' else 'declined' end,guest_hash=p_payload->>'new_hash' where id=p_id returning state into c.state;
 elsif p_action='revoke' then
  update public.beast_conversations set state='revoked' where id=p_id;
  c.state:='revoked';
 elsif p_action='send' then
  if c.state<>'accepted' then raise exception 'not accepted'; end if;
  if coalesce(p_payload->>'kind','') not in ('text','voice') or coalesce(p_payload->>'nonce','') !~ '^[A-Za-z0-9+/]{16}$' or length(coalesce(p_payload->>'ciphertext','')) not between 24 and 350000 or p_payload->>'ciphertext' !~ '^[A-Za-z0-9+/]+={0,2}$' then raise exception 'invalid message'; end if;
  if (select count(*) from public.beast_messages where conversation_id=p_id)>=200 then raise exception 'conversation storage limit'; end if;
  insert into public.beast_messages(id,conversation_id,sender,kind,nonce,ciphertext) values((p_payload->>'message_id')::uuid,p_id,role_name,p_payload->>'kind',p_payload->>'nonce',p_payload->>'ciphertext');
 elsif p_action='read' then
  if c.state='accepted' then
   select coalesce(jsonb_agg(to_jsonb(m) order by m.created_at,m.id),'[]'::jsonb) into result from (select id,sender,kind,nonce,ciphertext,created_at from public.beast_messages where conversation_id=p_id order by created_at desc,id desc limit 30) m;
  else result:='[]'::jsonb; end if;
  return jsonb_build_object('state',c.state,'messages',result);
 else raise exception 'invalid operation'; end if;
 return jsonb_build_object('state',c.state);
end $$;
revoke all on function public.beast_relay(text,uuid,text,jsonb) from public,anon,authenticated;
grant execute on function public.beast_relay(text,uuid,text,jsonb) to service_role;
commit;
