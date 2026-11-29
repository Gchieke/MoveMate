-- MoveMate: ZIP-code neighborhoods (2026-11-25)
-- Signup asks for a ZIP code; users sharing a ZIP are grouped into one
-- neighborhood (auto-created by the first signup from that ZIP).
alter table public.neighborhoods add column if not exists zip text;
create unique index if not exists neighborhoods_zip_unique
  on public.neighborhoods (zip) where zip is not null;
alter table public.profiles add column if not exists zip text;
