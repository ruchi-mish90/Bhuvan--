import { useEffect, useState } from "react";
import type { User } from "@supabase/supabase-js";
import { supabase } from "../lib/supabaseClient";

/**
 * The real signed-in Supabase user (or null if not signed in), kept in
 * sync with auth state changes. No fabricated profile fields -- Supabase
 * auth only reliably gives us email/id/created_at; anything beyond that
 * (full name, organization, role) would need a real backend profile
 * endpoint, which this app doesn't expose yet.
 */
export function useAuthUser() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    supabase.auth.getUser().then(({ data }) => {
      setUser(data.user ?? null);
      setLoading(false);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user ?? null);
    });

    return () => sub.subscription.unsubscribe();
  }, []);

  return { user, loading, isSignedIn: Boolean(user) };
}
