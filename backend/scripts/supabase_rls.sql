-- Row Level Security policies for Supabase Postgres.
-- Run this after Alembic migrations have created the tables (RLS is a
-- Postgres/Supabase concept, not something Alembic/SQLAlchemy models
-- express directly).
--
-- Convention: the FastAPI backend connects with the SERVICE ROLE key for
-- backend-owned writes (ingestion, forecasts, alerts) and BYPASSES RLS by
-- design. RLS here protects tables in case the frontend ever queries
-- Supabase directly with the user's own JWT (e.g. via supabase-js) for
-- read-heavy views, and protects user-owned rows (profiles, simulations,
-- reports, chat_history, notifications) from cross-user access.

-- ---- profiles ----
alter table profiles enable row level security;

create policy "Users can view their own profile"
  on profiles for select
  using (auth.uid() = user_id);

create policy "Users can update their own profile"
  on profiles for update
  using (auth.uid() = user_id);

create policy "Users can insert their own profile"
  on profiles for insert
  with check (auth.uid() = user_id);

-- ---- simulations ----
alter table simulations enable row level security;

create policy "Users can view their own simulations"
  on simulations for select
  using (auth.uid() = user_id);

create policy "Users can create their own simulations"
  on simulations for insert
  with check (auth.uid() = user_id);

-- ---- reports ----
alter table reports enable row level security;

create policy "Users can view their own reports"
  on reports for select
  using (auth.uid() = user_id);

create policy "Users can create their own reports"
  on reports for insert
  with check (auth.uid() = user_id);

-- ---- chat_history ----
alter table chat_history enable row level security;

create policy "Users can view their own chat history"
  on chat_history for select
  using (auth.uid() = user_id);

create policy "Users can insert their own chat messages"
  on chat_history for insert
  with check (auth.uid() = user_id);

-- ---- notifications ----
alter table notifications enable row level security;

create policy "Users can view their own notifications"
  on notifications for select
  using (auth.uid() = user_id);

create policy "Users can mark their own notifications read"
  on notifications for update
  using (auth.uid() = user_id);

-- ---- Public read-only reference/monitoring data ----
-- districts, climate_data, satellite_data, forecast_data and alerts are
-- public platform data (not user-owned), so RLS stays disabled and reads
-- are open; writes only ever happen via the service-role backend.
alter table districts disable row level security;
alter table climate_data disable row level security;
alter table satellite_data disable row level security;
alter table forecast_data disable row level security;
alter table alerts disable row level security;
alter table system_logs disable row level security; -- backend/service-role only, never queried by frontend
