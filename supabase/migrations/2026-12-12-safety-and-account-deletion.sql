-- MoveMate safety controls required for App Store review:
-- content reports, user blocking, and profile deletion support.
create table if not exists public.content_reports (
  id uuid primary key default gen_random_uuid(),
  reporter_id uuid not null references public.profiles(id) on delete cascade,
  reported_user_id uuid references public.profiles(id) on delete set null,
  move_id uuid references public.moves(id) on delete set null,
  reason text not null check (char_length(reason) between 1 and 120),
  details text check (details is null or char_length(details) <= 1000),
  status text not null default 'open' check (status in ('open','reviewing','resolved','dismissed')),
  created_at timestamptz not null default now()
);

create table if not exists public.user_blocks (
  blocker_id uuid not null references public.profiles(id) on delete cascade,
  blocked_id uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker_id, blocked_id),
  check (blocker_id <> blocked_id)
);

alter table public.content_reports enable row level security;
alter table public.user_blocks enable row level security;

drop policy if exists "users can submit own reports" on public.content_reports;
create policy "users can submit own reports"
  on public.content_reports for insert to authenticated
  with check (reporter_id = auth.uid());

drop policy if exists "users can read own reports" on public.content_reports;
create policy "users can read own reports"
  on public.content_reports for select to authenticated
  using (reporter_id = auth.uid());

drop policy if exists "users can read own blocks" on public.user_blocks;
create policy "users can read own blocks"
  on public.user_blocks for select to authenticated
  using (blocker_id = auth.uid());

drop policy if exists "users can create own blocks" on public.user_blocks;
create policy "users can create own blocks"
  on public.user_blocks for insert to authenticated
  with check (blocker_id = auth.uid() and blocked_id <> auth.uid());

drop policy if exists "users can remove own blocks" on public.user_blocks;
create policy "users can remove own blocks"
  on public.user_blocks for delete to authenticated
  using (blocker_id = auth.uid());

drop policy if exists "users can delete own profile" on public.profiles;
create policy "users can delete own profile"
  on public.profiles for delete to authenticated
  using (id = auth.uid());
