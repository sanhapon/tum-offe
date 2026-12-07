-- Phase 0 Waitlist table for Thai Webtoon Video-Gen SaaS
-- Run this in Supabase SQL Editor (https://supabase.com/dashboard)

create table if not exists public.waitlist (
  id uuid primary key default gen_random_uuid(),
  email text not null,
  creator_type text not null default 'comedy',
  preferred_plan text not null default 'free_first',
  video_concept text,
  utm_source text,
  country text,
  created_at timestamptz not null default now()
);

-- Enforce case-insensitive unique email
create unique index if not exists waitlist_email_lower_idx
  on public.waitlist (lower(email));

-- Enable Row Level Security (public can INSERT only; nobody can read/modify via anon key)
alter table public.waitlist enable row level security;

drop policy if exists "Allow public waitlist inserts" on public.waitlist;
create policy "Allow public waitlist inserts"
  on public.waitlist
  for insert
  to anon, authenticated
  with check (
    length(trim(email)) between 5 and 254
    and position('@' in email) > 1
    and (video_concept is null or length(video_concept) <= 500)
  );
