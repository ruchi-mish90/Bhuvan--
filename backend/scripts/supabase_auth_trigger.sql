-- Keeps public.users (and an empty profiles row) in sync with Supabase's
-- managed auth.users table whenever someone signs up via Supabase Auth.
-- Run this once against your Supabase project's SQL editor after the
-- Alembic migrations have created public.users / public.profiles.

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
