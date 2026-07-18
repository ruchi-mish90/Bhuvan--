-- =============================================================================
-- Climate Disaster Intelligence Platform — FINAL production Supabase schema
-- =============================================================================
-- Verified 1:1 against:
--   backend/app/models/*.py            (SQLAlchemy models — source of truth)
--   backend/alembic/versions/0001_*.py (only migration in the repo)
--   backend/scripts/supabase_setup.sql, supabase_rls.sql, supabase_auth_trigger.sql
--   backend/app/repositories/*.py      (every query checked — ORM only, no raw SQL,
--                                        no columns referenced outside the models)
--   backend/app/core/supabase_client.py (storage bucket usage)
--
-- Result: models, migration, and the project's own supabase_setup.sql already
-- agreed with each other exactly. Nothing was missing, nothing was extra.
-- The ONE real gap found: the code uploads report PDFs to a Supabase Storage
-- bucket named "climate-reports" (see SUPABASE_STORAGE_BUCKET in settings.py /
-- .env.example) but no SQL anywhere created that bucket. Added in section 9.
--
-- Safe to run top-to-bottom, multiple times (idempotent).
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 0. Extensions
-- -----------------------------------------------------------------------------
-- Supabase projects have pgcrypto enabled by default (gen_random_uuid()).
-- No PostGIS / JSONB anywhere in the codebase (confirmed by grep across
-- app/models, app/repositories, app/services) — coordinates are plain
-- double precision lat/lng columns, JSON payloads are stored as text.
create extension if not exists pgcrypto;


-- -----------------------------------------------------------------------------
-- 1. Enum types (names/values match values_callable=lambda x: [e.value ...]
--    on every Enum() column in the models — i.e. the enum LABELS in Postgres
--    are the lowercase string .value, not the Python member name)
-- -----------------------------------------------------------------------------
do $$ begin
  create type disaster_type_enum as enum ('flood', 'cyclone', 'drought', 'heatwave');
exception when duplicate_object then null; end $$;

do $$ begin
  create type risk_level_enum as enum ('low', 'moderate', 'high', 'severe');
exception when duplicate_object then null; end $$;

do $$ begin
  create type alert_status_enum as enum ('active', 'resolved', 'expired');
exception when duplicate_object then null; end $$;

do $$ begin
  create type simulation_status_enum as enum ('queued', 'running', 'completed', 'failed');
exception when duplicate_object then null; end $$;

do $$ begin
  create type report_status_enum as enum ('pending', 'generating', 'ready', 'failed');
exception when duplicate_object then null; end $$;

do $$ begin
  create type report_type_enum as enum ('district_summary', 'disaster_risk', 'climate_trend', 'custom');
exception when duplicate_object then null; end $$;

do $$ begin
  create type message_role_enum as enum ('user', 'assistant', 'system');
exception when duplicate_object then null; end $$;

do $$ begin
  create type notification_type_enum as enum ('alert', 'simulation', 'report', 'system');
exception when duplicate_object then null; end $$;

do $$ begin
  create type log_level_enum as enum ('debug', 'info', 'warning', 'error', 'critical');
exception when duplicate_object then null; end $$;


-- -----------------------------------------------------------------------------
-- 2. districts — reference table (app/models/district.py)
-- -----------------------------------------------------------------------------
create table if not exists districts (
  id            uuid primary key default gen_random_uuid(),
  name          varchar(150) not null,
  state         varchar(150) not null,
  code          varchar(20)  not null unique,
  latitude      double precision not null,
  longitude     double precision not null,
  population    integer,
  area_sq_km    double precision,
  geojson_url   varchar(500),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index if not exists ix_districts_name       on districts (name);
create index if not exists ix_districts_state      on districts (state);
create index if not exists ix_districts_code       on districts (code);
create index if not exists ix_districts_state_name on districts (state, name);


-- -----------------------------------------------------------------------------
-- 3. users / profiles — mirrors Supabase auth.users (app/models/user.py)
-- -----------------------------------------------------------------------------
create table if not exists users (
  id         uuid primary key,  -- MUST match auth.users.id (JWT sub claim)
  email      varchar(255) not null unique,
  is_active  boolean not null default true,
  role       varchar(50) not null default 'authenticated',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ix_users_email on users (email);

create table if not exists profiles (
  id                        uuid primary key default gen_random_uuid(),
  user_id                   uuid not null unique references users(id) on delete cascade,
  full_name                 varchar(255),
  avatar_url                varchar(500),
  organization              varchar(255),
  preferred_district_id     uuid references districts(id),
  notification_preferences  varchar(1000),
  created_at                timestamptz not null default now(),
  updated_at                timestamptz not null default now()
);
create index if not exists ix_profiles_user_id on profiles (user_id);


-- -----------------------------------------------------------------------------
-- 4. climate_data / satellite_data / forecast_data
-- -----------------------------------------------------------------------------
create table if not exists climate_data (
  id                      uuid primary key default gen_random_uuid(),
  district_id             uuid not null references districts(id) on delete cascade,
  record_date             date not null,
  temperature_avg_c       double precision,
  temperature_min_c       double precision,
  temperature_max_c       double precision,
  humidity_pct            double precision,
  precipitation_mm        double precision,
  wind_speed_ms           double precision,
  solar_radiation_kwh_m2  double precision,
  air_quality_index       double precision,
  source                  varchar(50) not null default 'NASA_POWER',
  created_at              timestamptz not null default now(),
  updated_at              timestamptz not null default now()
);
create index if not exists ix_climate_data_district_id on climate_data (district_id);
create unique index if not exists ix_climate_district_date on climate_data (district_id, record_date);

create table if not exists satellite_data (
  id              uuid primary key default gen_random_uuid(),
  district_id     uuid references districts(id) on delete set null,
  capture_date    date not null,
  layer_type      varchar(100) not null,
  image_url       varchar(1000) not null,
  thumbnail_url   varchar(1000),
  bounding_box    varchar(200),
  resolution_m    double precision,
  provider        varchar(50) not null default 'NASA_GIBS',
  cloud_cover_pct double precision,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists ix_satellite_data_district_id  on satellite_data (district_id);
create index if not exists ix_satellite_data_capture_date on satellite_data (capture_date);
create index if not exists ix_satellite_district_date     on satellite_data (district_id, capture_date);

create table if not exists forecast_data (
  id                    uuid primary key default gen_random_uuid(),
  district_id           uuid not null references districts(id) on delete cascade,
  disaster_type         disaster_type_enum not null,
  forecast_date         date not null,
  horizon_days          integer not null default 7,
  risk_score            double precision not null,
  risk_level            risk_level_enum not null,
  probability_pct       double precision,
  confidence_pct        double precision,
  model_version         varchar(50) not null default 'v1.0',
  contributing_factors  varchar(1000),
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now()
);
create index if not exists ix_forecast_data_district_id   on forecast_data (district_id);
create index if not exists ix_forecast_data_disaster_type on forecast_data (disaster_type);
create index if not exists ix_forecast_district_type_date on forecast_data (district_id, disaster_type, forecast_date);


-- -----------------------------------------------------------------------------
-- 5. alerts / simulations / reports / chat_history / notifications / system_logs
-- -----------------------------------------------------------------------------
create table if not exists alerts (
  id             uuid primary key default gen_random_uuid(),
  district_id    uuid not null references districts(id) on delete cascade,
  disaster_type  disaster_type_enum not null,
  severity       risk_level_enum not null,
  title          varchar(255) not null,
  message        text not null,
  status         alert_status_enum not null default 'active',
  source         varchar(50) not null default 'system',
  is_broadcast   boolean not null default false,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index if not exists ix_alerts_district_id     on alerts (district_id);
create index if not exists ix_alerts_status          on alerts (status);
create index if not exists ix_alerts_district_status  on alerts (district_id, status);

create table if not exists simulations (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid references users(id) on delete set null,
  district_id      uuid not null references districts(id) on delete cascade,
  disaster_type    disaster_type_enum not null,
  parameters       text not null,
  status           simulation_status_enum not null default 'queued',
  progress_pct     double precision not null default 0.0,
  result           text,
  error_message    text,
  celery_task_id   varchar(255),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index if not exists ix_simulations_user_id     on simulations (user_id);
create index if not exists ix_simulations_district_id on simulations (district_id);
create index if not exists ix_simulations_status      on simulations (status);

create table if not exists reports (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid references users(id) on delete set null,
  district_id    uuid references districts(id) on delete set null,
  title          varchar(255) not null,
  report_type    report_type_enum not null default 'custom',
  status         report_status_enum not null default 'pending',
  parameters     text,
  file_url       varchar(1000),
  file_format    varchar(10) not null default 'pdf',
  error_message  text,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index if not exists ix_reports_user_id on reports (user_id);
create index if not exists ix_reports_status  on reports (status);

create table if not exists chat_history (
  id                    uuid primary key default gen_random_uuid(),
  user_id               uuid references users(id) on delete cascade,
  session_id            uuid not null,
  role                  message_role_enum not null,
  content               text not null,
  context_district_id   uuid references districts(id) on delete set null,
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now()
);
create index if not exists ix_chat_history_user_id    on chat_history (user_id);
create index if not exists ix_chat_history_session_id on chat_history (session_id);

create table if not exists notifications (
  id                    uuid primary key default gen_random_uuid(),
  user_id               uuid references users(id) on delete cascade,
  type                  notification_type_enum not null default 'system',
  title                 varchar(255) not null,
  message               text not null,
  is_read               boolean not null default false,
  related_entity_id     uuid,
  related_entity_type   varchar(50),
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now()
);
create index if not exists ix_notifications_user_id on notifications (user_id);
create index if not exists ix_notifications_is_read on notifications (is_read);

create table if not exists system_logs (
  id            uuid primary key default gen_random_uuid(),
  level         log_level_enum not null,
  source        varchar(100) not null,
  message       text not null,
  metadata_json text,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index if not exists ix_system_logs_level  on system_logs (level);
create index if not exists ix_system_logs_source on system_logs (source);


-- -----------------------------------------------------------------------------
-- 6. Seed districts — 30 real Indian districts, exactly matching
--    backend/scripts/seed_districts.py (verified field-for-field).
--    Idempotent: skips rows whose code already exists.
-- -----------------------------------------------------------------------------
insert into districts (name, state, code, latitude, longitude, population) values
  ('Leh', 'Ladakh', 'LA-LEH', 34.1526, 77.5771, 133487),
  ('Shimla', 'Himachal Pradesh', 'HP-SHI', 31.1048, 77.1734, 814010),
  ('Dehradun', 'Uttarakhand', 'UK-DDN', 30.3165, 78.0322, 578420),
  ('Amritsar', 'Punjab', 'PB-ASR', 31.6340, 74.8723, 2490656),
  ('Jaipur', 'Rajasthan', 'RJ-JAI', 26.9124, 75.7873, 3073350),
  ('Lucknow', 'Uttar Pradesh', 'UP-LKO', 26.8467, 80.9462, 2901474),
  ('Ahmedabad', 'Gujarat', 'GJ-AMD', 23.0225, 72.5714, 5570585),
  ('Mumbai Suburban', 'Maharashtra', 'MH-MSB', 19.0760, 72.8777, 9356962),
  ('Pune', 'Maharashtra', 'MH-PUN', 18.5204, 73.8567, 9426959),
  ('Panaji', 'Goa', 'GA-PAN', 15.4989, 73.8278, 818008),
  ('Bhopal', 'Madhya Pradesh', 'MP-BHO', 23.2599, 77.4126, 1798218),
  ('Raipur', 'Chhattisgarh', 'CG-RAI', 21.2514, 81.6296, 1010087),
  ('Kolkata', 'West Bengal', 'WB-KOL', 22.5726, 88.3639, 4496694),
  ('Bhubaneswar', 'Odisha', 'OR-BBS', 20.2961, 85.8245, 837737),
  ('Patna', 'Bihar', 'BR-PAT', 25.5941, 85.1376, 2046652),
  ('Ranchi', 'Jharkhand', 'JH-RAN', 23.3441, 85.3096, 1073440),
  ('Guwahati', 'Assam', 'AS-GHY', 26.1445, 91.7362, 963429),
  ('Imphal West', 'Manipur', 'MN-IMP', 24.8170, 93.9532, 517992),
  ('Agartala', 'Tripura', 'TR-AGT', 23.8315, 91.2868, 1725739),
  ('Chennai', 'Tamil Nadu', 'TN-CHE', 13.0827, 80.2707, 4646732),
  ('Bengaluru Urban', 'Karnataka', 'KA-BLR', 12.9716, 77.5946, 9621551),
  ('Hyderabad', 'Telangana', 'TG-HYD', 17.3850, 78.4867, 6809970),
  ('Kochi', 'Kerala', 'KL-KOC', 9.9312, 76.2673, 3282388),
  ('Thiruvananthapuram', 'Kerala', 'KL-TVM', 8.5241, 76.9366, 957730),
  ('Visakhapatnam', 'Andhra Pradesh', 'AP-VIZ', 17.6868, 83.2185, 4290589),
  ('South Andaman', 'Andaman and Nicobar Islands', 'AN-SAN', 11.7401, 92.6586, 238142),
  ('Lakshadweep', 'Lakshadweep', 'LD-LAK', 10.5667, 72.6417, 64473),
  ('Surat', 'Gujarat', 'GJ-SUR', 21.1702, 72.8311, 6081322),
  ('Nagpur', 'Maharashtra', 'MH-NAG', 21.1458, 79.0882, 4653171),
  ('Varanasi', 'Uttar Pradesh', 'UP-VNS', 25.3176, 82.9739, 3676841)
on conflict (code) do nothing;


-- -----------------------------------------------------------------------------
-- 7. Auth sync trigger — public.users/profiles mirror Supabase auth.users
--    (backend/scripts/supabase_auth_trigger.sql)
-- -----------------------------------------------------------------------------
create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  insert into public.users (id, email, is_active, role)
  values (new.id, new.email, true, coalesce(new.role, 'authenticated'))
  on conflict (id) do nothing;

  insert into public.profiles (id, user_id)
  values (gen_random_uuid(), new.id)
  on conflict (user_id) do nothing;

  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_auth_user();


-- -----------------------------------------------------------------------------
-- 8. Row Level Security (backend/scripts/supabase_rls.sql)
-- -----------------------------------------------------------------------------
-- Convention: the FastAPI backend connects with the SERVICE ROLE key for
-- backend-owned writes (ingestion, forecasts, alerts) and BYPASSES RLS by
-- design. RLS here protects user-owned rows in case the frontend ever
-- queries Supabase directly with the user's own JWT.

alter table profiles enable row level security;
drop policy if exists "Users can view their own profile" on profiles;
create policy "Users can view their own profile"
  on profiles for select using (auth.uid() = user_id);
drop policy if exists "Users can update their own profile" on profiles;
create policy "Users can update their own profile"
  on profiles for update using (auth.uid() = user_id);
drop policy if exists "Users can insert their own profile" on profiles;
create policy "Users can insert their own profile"
  on profiles for insert with check (auth.uid() = user_id);

alter table simulations enable row level security;
drop policy if exists "Users can view their own simulations" on simulations;
create policy "Users can view their own simulations"
  on simulations for select using (auth.uid() = user_id);
drop policy if exists "Users can create their own simulations" on simulations;
create policy "Users can create their own simulations"
  on simulations for insert with check (auth.uid() = user_id);

alter table reports enable row level security;
drop policy if exists "Users can view their own reports" on reports;
create policy "Users can view their own reports"
  on reports for select using (auth.uid() = user_id);
drop policy if exists "Users can create their own reports" on reports;
create policy "Users can create their own reports"
  on reports for insert with check (auth.uid() = user_id);

alter table chat_history enable row level security;
drop policy if exists "Users can view their own chat history" on chat_history;
create policy "Users can view their own chat history"
  on chat_history for select using (auth.uid() = user_id);
drop policy if exists "Users can insert their own chat messages" on chat_history;
create policy "Users can insert their own chat messages"
  on chat_history for insert with check (auth.uid() = user_id);

alter table notifications enable row level security;
drop policy if exists "Users can view their own notifications" on notifications;
create policy "Users can view their own notifications"
  on notifications for select using (auth.uid() = user_id);
drop policy if exists "Users can mark their own notifications read" on notifications;
create policy "Users can mark their own notifications read"
  on notifications for update using (auth.uid() = user_id);

-- Public read-only reference/monitoring data: not user-owned, so RLS stays
-- disabled and reads are open; writes only ever happen via the service-role
-- backend key (which bypasses RLS regardless).
alter table districts      disable row level security;
alter table climate_data   disable row level security;
alter table satellite_data disable row level security;
alter table forecast_data  disable row level security;
alter table alerts         disable row level security;
alter table system_logs    disable row level security;


-- -----------------------------------------------------------------------------
-- 9. Storage bucket — CORRECTION vs. the repo's existing SQL
-- -----------------------------------------------------------------------------
-- app/core/supabase_client.py uploads generated report PDFs to bucket
-- settings.SUPABASE_STORAGE_BUCKET, which defaults to "climate-reports"
-- (see backend/.env.example). Neither supabase_setup.sql nor any other
-- script in the repo actually creates this bucket — without this insert,
-- report generation (POST /reports, report_service.py) fails at runtime
-- with "Bucket not found" the first time it's used. Created here,
-- idempotently, as a public bucket (report PDFs are fetched via public
-- URL — see upload_file_to_storage()'s get_public_url call).
insert into storage.buckets (id, name, public)
values ('climate-reports', 'climate-reports', true)
on conflict (id) do nothing;

-- Storage objects in this bucket are only ever written by the service-role
-- backend (which bypasses RLS), but allow public read so the report URLs
-- returned to the frontend work without a signed-URL round trip.
drop policy if exists "Public read access to climate-reports" on storage.objects;
create policy "Public read access to climate-reports"
  on storage.objects for select
  using (bucket_id = 'climate-reports');


-- =============================================================================
-- Done. Verify:
--   select count(*) from districts;      -- expect 30
--   select * from storage.buckets where id = 'climate-reports';  -- expect 1 row
--   select * from climate_data limit 5;  -- empty until backfill_climate.py runs
-- =============================================================================
