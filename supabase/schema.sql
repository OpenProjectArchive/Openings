-- Openings: 저장한 공고와 지원 단계. Supabase의 SQL Editor에 붙여 넣고 한 번 실행한다(다시 실행해도 안전하다).
create table if not exists public.applications (
  user_id    uuid     not null default auth.uid() references auth.users (id) on delete cascade,
  url        text     not null check (url ~ '^https://' and length(url) <= 1000),
  stage      smallint not null default 0 check (stage between 0 and 3),
  job        jsonb    not null default '{}' check (jsonb_typeof(job) = 'object' and length(job::text) <= 6000),
  deleted    boolean  not null default false, -- 다른 기기에도 삭제를 알리려고 행을 남긴다
  changed_at bigint   not null,               -- 사용자가 바꾼 시각 (ms)
  primary key (user_id, url)
);

alter table public.applications enable row level security;
revoke all on public.applications from anon, authenticated;
grant select, insert, update, delete on public.applications to authenticated;

drop policy if exists "own rows" on public.applications;
create policy "own rows" on public.applications for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- 늦게 도착한 옛 변경이 새 변경을 덮어쓰지 못하게 한다. 시계가 빠른 기기의 시각은 현재로 맞춘다.
create or replace function public.applications_keep_newest() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.changed_at := least(new.changed_at, (extract(epoch from clock_timestamp()) * 1000)::bigint);
  if tg_op = 'UPDATE' and new.changed_at < old.changed_at then return null; end if;
  return new;
end $$;

drop trigger if exists keep_newest on public.applications;
create trigger keep_newest before insert or update on public.applications
  for each row execute function public.applications_keep_newest();
