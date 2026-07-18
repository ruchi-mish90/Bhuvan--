import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Menu, Bell, Search, Wifi, MapPin, Satellite as SatelliteIcon, LogOut, LogIn } from 'lucide-react';
import NotificationPanel from './NotificationPanel';
import { useDistricts } from '../../hooks/useDistricts';
import { useSatelliteLayers } from '../../hooks/useSatellite';
import { useAuthUser } from '../../hooks/useAuthUser';
import { useNotifications } from '../../hooks/useNotifications';
import { supabase } from '../../lib/supabaseClient';

export default function Navbar({ onMenuClick, title }: { onMenuClick: () => void; title: string }) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [time, setTime] = useState(new Date());
  const [query, setQuery] = useState('');
  const [resultsOpen, setResultsOpen] = useState(false);
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);

  const districts = useDistricts();
  const layers = useSatelliteLayers();
  const { user, isSignedIn } = useAuthUser();
  const { data: notifications } = useNotifications();
  const unreadCount = isSignedIn ? notifications.filter((n) => !n.is_read).length : 0;
  const [profileOpen, setProfileOpen] = useState(false);

  async function handleSignOut() {
    await supabase.auth.signOut();
    setProfileOpen(false);
  }

  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  const districtMatches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return (districts.data ?? [])
      .filter((d) => d.name.toLowerCase().includes(q) || d.state.toLowerCase().includes(q))
      .slice(0, 5);
  }, [query, districts.data]);

  const layerMatches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return (layers.data ?? []).filter((l) => l.layer_name.toLowerCase().includes(q)).slice(0, 4);
  }, [query, layers.data]);

  const hasResults = districtMatches.length > 0 || layerMatches.length > 0;

  function goToDistrict(districtId: string) {
    navigate(`/climate-monitor?district=${districtId}`);
    setQuery('');
    setResultsOpen(false);
    inputRef.current?.blur();
  }

  function goToLayer(layerId: string) {
    navigate(`/satellite-explorer?layer=${layerId}`);
    setQuery('');
    setResultsOpen(false);
    inputRef.current?.blur();
  }

  return (
    <>
      <header className="sticky top-0 z-30 flex h-16 items-center gap-4 border-b border-glass-border bg-void/70 px-4 backdrop-blur-xl lg:px-6">
        <button onClick={onMenuClick} className="text-ink-muted hover:text-ink-primary lg:hidden">
          <Menu size={20} />
        </button>
        <div>
          <p className="font-display text-base font-semibold text-ink-primary">{title}</p>
        </div>

        <div className="ml-auto flex items-center gap-2 sm:gap-4">
          <div className="relative hidden md:block">
            <div className="flex items-center gap-2 rounded-lg border border-glass-border bg-white/5 px-3 py-1.5">
              <Search size={14} className="text-ink-faint" />
              <input
                ref={inputRef}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setResultsOpen(true);
                }}
                onFocus={() => setResultsOpen(true)}
                onBlur={() => setTimeout(() => setResultsOpen(false), 120)}
                onKeyDown={(e) => {
                  if (e.key === 'Escape') {
                    setQuery('');
                    setResultsOpen(false);
                    inputRef.current?.blur();
                  } else if (e.key === 'Enter' && districtMatches[0]) {
                    goToDistrict(districtMatches[0].id);
                  }
                }}
                placeholder="Search districts, satellites..."
                className="w-48 bg-transparent text-sm text-ink-primary placeholder:text-ink-faint focus:outline-none"
              />
            </div>

            {resultsOpen && query.trim() && (
              <div className="absolute right-0 top-full z-40 mt-2 w-80 overflow-hidden rounded-lg border border-glass-border bg-void-700/95 shadow-xl backdrop-blur-xl">
                {!hasResults && (
                  <p className="px-3 py-4 text-center text-xs text-ink-faint">No matches for "{query}"</p>
                )}
                {districtMatches.length > 0 && (
                  <div className="border-b border-glass-border py-1.5">
                    <p className="px-3 pb-1 pt-1 font-mono text-[10px] uppercase tracking-wider text-ink-faint">Districts</p>
                    {districtMatches.map((d) => (
                      <button
                        key={d.id}
                        onMouseDown={(e) => e.preventDefault()}
                        onClick={() => goToDistrict(d.id)}
                        className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm text-ink-primary hover:bg-white/5"
                      >
                        <MapPin size={13} className="shrink-0 text-signal" />
                        <span className="truncate">{d.name}, {d.state}</span>
                      </button>
                    ))}
                  </div>
                )}
                {layerMatches.length > 0 && (
                  <div className="py-1.5">
                    <p className="px-3 pb-1 pt-1 font-mono text-[10px] uppercase tracking-wider text-ink-faint">Satellite Layers</p>
                    {layerMatches.map((l) => (
                      <button
                        key={l.layer_id}
                        onMouseDown={(e) => e.preventDefault()}
                        onClick={() => goToLayer(l.layer_id)}
                        className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm text-ink-primary hover:bg-white/5"
                      >
                        <SatelliteIcon size={13} className="shrink-0 text-telemetry" />
                        <span className="truncate">{l.layer_name}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="hidden items-center gap-1.5 rounded-lg border border-sat-green/30 bg-sat-green/10 px-2.5 py-1.5 font-mono text-[11px] text-sat-green sm:flex">
            <Wifi size={12} />
            LIVE
          </div>

          <p className="hidden font-mono text-xs text-ink-muted md:block">
            {time.toLocaleTimeString('en-IN', { hour12: false })} IST
          </p>

          <button
            onClick={() => setPanelOpen(true)}
            className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-glass-border text-ink-muted hover:text-ink-primary hover:border-telemetry/40"
          >
            <Bell size={16} />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-signal font-mono text-[9px] text-void">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          <div className="relative">
            {isSignedIn ? (
              <button
                onClick={() => setProfileOpen((o) => !o)}
                className="flex h-9 w-9 items-center justify-center rounded-full border border-glass-borderStrong bg-gradient-to-br from-telemetry/30 to-signal/30 text-xs font-semibold text-ink-primary"
                title={user?.email}
              >
                {user?.email?.[0]?.toUpperCase() ?? '?'}
              </button>
            ) : (
              <Link
                to="/auth"
                className="flex h-9 items-center gap-1.5 rounded-lg border border-signal/30 bg-signal/10 px-3 text-xs font-medium text-signal hover:bg-signal/20"
              >
                <LogIn size={13} /> Sign In
              </Link>
            )}

            {profileOpen && isSignedIn && (
              <div className="absolute right-0 top-full z-40 mt-2 w-56 overflow-hidden rounded-lg border border-glass-border bg-void-700/95 shadow-xl backdrop-blur-xl">
                <div className="border-b border-glass-border px-3 py-2.5">
                  <p className="truncate text-xs text-ink-primary">{user?.email}</p>
                </div>
                <button
                  onClick={handleSignOut}
                  className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-sat-red hover:bg-white/5"
                >
                  <LogOut size={14} /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>
      <NotificationPanel open={panelOpen} onClose={() => setPanelOpen(false)} />
    </>
  );
}
