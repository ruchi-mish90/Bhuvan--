import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Mail, Lock, LogIn, UserPlus, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { supabase } from '../lib/supabaseClient';
import Button from '../components/ui/Button';
import GlassCard from '../components/ui/GlassCard';

type Mode = 'signin' | 'signup';

export default function Auth() {
  const [mode, setMode] = useState<Mode>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Real Supabase behavior: signUp() may or may not create an active
  // session depending on whether email confirmation is required for this
  // project. Both are handled honestly below rather than assuming one.
  const [confirmationSent, setConfirmationSent] = useState(false);
  const navigate = useNavigate();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      if (mode === 'signup') {
        const { data, error: signUpError } = await supabase.auth.signUp({ email, password });
        if (signUpError) throw signUpError;
        if (data.session) {
          // Email confirmation is disabled for this project -- signed in immediately.
          navigate('/dashboard');
        } else {
          // Email confirmation is required -- there's a real pending user,
          // but no session yet. Tell the person honestly instead of
          // pretending sign-up finished.
          setConfirmationSent(true);
        }
      } else {
        const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });
        if (signInError) throw signInError;
        navigate('/dashboard');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-void px-4">
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
        className="w-full max-w-sm"
      >
        <div className="mb-6 text-center">
          <Link to="/" className="font-display text-lg font-semibold text-ink-primary">
            BHUVAN<span className="text-signal">-∞</span>
          </Link>
          <p className="mt-1 text-xs uppercase tracking-widest text-ink-faint">Digital Twin · India</p>
        </div>

        <GlassCard hud={false}>
          {confirmationSent ? (
            <div className="flex flex-col items-center gap-3 py-4 text-center">
              <CheckCircle2 size={28} className="text-sat-green" />
              <p className="text-sm font-medium text-ink-primary">Check your inbox</p>
              <p className="text-xs text-ink-muted">
                We sent a confirmation link to <span className="text-ink-primary">{email}</span>. Click it to
                activate your account, then sign in here.
              </p>
              <Button variant="secondary" size="sm" onClick={() => { setConfirmationSent(false); setMode('signin'); }}>
                Back to sign in
              </Button>
            </div>
          ) : (
            <>
              <div className="mb-5 flex rounded-lg border border-glass-border p-1">
                <button
                  type="button"
                  onClick={() => { setMode('signin'); setError(null); }}
                  className={`flex-1 rounded-md py-1.5 text-sm font-medium transition-colors ${mode === 'signin' ? 'bg-signal/15 text-signal' : 'text-ink-faint hover:text-ink-muted'}`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => { setMode('signup'); setError(null); }}
                  className={`flex-1 rounded-md py-1.5 text-sm font-medium transition-colors ${mode === 'signup' ? 'bg-signal/15 text-signal' : 'text-ink-faint hover:text-ink-muted'}`}
                >
                  Sign Up
                </button>
              </div>

              <form onSubmit={handleSubmit} className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs text-ink-muted">Email</label>
                  <div className="flex items-center gap-2 rounded-lg border border-glass-border bg-white/5 px-3 py-2.5 transition-colors focus-within:border-telemetry/50 focus-within:bg-white/[0.07]">
                    <Mail size={15} className="text-ink-faint" />
                    <input
                      type="email"
                      required
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full bg-transparent text-sm text-ink-primary placeholder:text-ink-faint focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs text-ink-muted">Password</label>
                  <div className="flex items-center gap-2 rounded-lg border border-glass-border bg-white/5 px-3 py-2.5 transition-colors focus-within:border-telemetry/50 focus-within:bg-white/[0.07]">
                    <Lock size={15} className="text-ink-faint" />
                    <input
                      type="password"
                      required
                      minLength={6}
                      autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full bg-transparent text-sm text-ink-primary placeholder:text-ink-faint focus:outline-none"
                    />
                  </div>
                  {mode === 'signup' && <p className="mt-1 text-[11px] text-ink-faint">At least 6 characters.</p>}
                </div>

                {error && (
                  <div className="flex items-start gap-2 rounded-lg border border-sat-red/30 bg-sat-red/10 px-3 py-2 text-xs text-sat-red">
                    <AlertCircle size={14} className="mt-0.5 shrink-0" />
                    <span>{error}</span>
                  </div>
                )}

                <Button type="submit" disabled={loading} className="w-full">
                  {loading ? (
                    <Loader2 size={16} className="animate-spin" />
                  ) : mode === 'signup' ? (
                    <UserPlus size={16} />
                  ) : (
                    <LogIn size={16} />
                  )}
                  {loading ? 'Please wait…' : mode === 'signup' ? 'Create account' : 'Sign in'}
                </Button>
              </form>
            </>
          )}
        </GlassCard>

        <p className="mt-4 text-center text-xs text-ink-faint">
          <Link to="/" className="hover:text-ink-muted">← Back to home</Link>
        </p>
      </motion.div>
    </div>
  );
}
