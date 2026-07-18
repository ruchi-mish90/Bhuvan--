import { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import { useDistricts } from '../hooks/useDistricts';
import { useSendChatMessage } from '../hooks/useChat';
import { Bot, User, Send, Sparkles } from 'lucide-react';
import { cn } from '../lib/utils';

interface LocalMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

const suggestedPrompts = [
  'What is the current risk outlook for this district?',
  'Summarize the last 7 days of climate readings here.',
  'Which hazard is most likely to affect this district?',
  'Explain the district health score breakdown.',
];

export default function AiAssistant() {
  const districts = useDistricts();
  const [districtId, setDistrictId] = useState<string | undefined>(undefined);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<LocalMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: 'Ask me about climate anomalies, disaster risk, or forecasts for any monitored district. Answers come from the live backend, grounded in that district\'s recent readings.',
      timestamp: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [input, setInput] = useState('');
  const endRef = useRef<HTMLDivElement>(null);

  const send = useSendChatMessage();

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, send.isPending]);

  function handleSend(text: string) {
    if (!text.trim() || send.isPending) return;
    const userMsg: LocalMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }),
    };
    setMessages((m) => [...m, userMsg]);
    setInput('');

    send.mutate(
      { message: text, session_id: sessionId, district_id: districtId },
      {
        onSuccess: (res) => {
          setSessionId(res.session_id);
          setMessages((m) => [
            ...m,
            {
              id: crypto.randomUUID(),
              role: 'assistant',
              content: res.reply,
              timestamp: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }),
            },
          ]);
        },
        onError: (err) => {
          setMessages((m) => [
            ...m,
            {
              id: crypto.randomUUID(),
              role: 'assistant',
              content: `I couldn't reach the backend: ${err.message}`,
              timestamp: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }),
            },
          ]);
        },
      }
    );
  }

  return (
    <AppLayout title="AI Assistant">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_280px]">
        <GlassCard hud={false} className="flex h-[calc(100vh-140px)] flex-col p-0">
          <div className="flex items-center justify-between gap-3 border-b border-glass-border px-5 py-4">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-full border border-telemetry/30 bg-telemetry/10 text-telemetry">
                <Bot size={16} />
              </div>
              <div>
                <p className="font-display text-sm font-semibold text-ink-primary">BHUVAN Assistant</p>
                <p className="flex items-center gap-1.5 text-[11px] text-sat-green"><span className="h-1.5 w-1.5 rounded-full bg-sat-green" /> Live · /api/chat</p>
              </div>
            </div>
            <select
              value={districtId ?? ''}
              onChange={(e) => setDistrictId(e.target.value || undefined)}
              className="rounded-lg border border-glass-border bg-void-800 px-2 py-1.5 text-xs text-ink-primary focus:outline-none focus:ring-1 focus:ring-signal/50"
            >
              <option value="">No district context</option>
              {(districts.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>{d.name}, {d.state}</option>
              ))}
            </select>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto px-5 py-5">
            {messages.map((m) => (
              <motion.div
                key={m.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn('flex gap-3', m.role === 'user' && 'flex-row-reverse')}
              >
                <div className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-full border', m.role === 'user' ? 'border-signal/30 bg-signal/10 text-signal' : 'border-telemetry/30 bg-telemetry/10 text-telemetry')}>
                  {m.role === 'user' ? <User size={14} /> : <Bot size={14} />}
                </div>
                <div className={cn('max-w-[80%] rounded-xl border px-4 py-2.5 text-sm leading-relaxed', m.role === 'user' ? 'border-signal/20 bg-signal/[0.06] text-ink-primary' : 'border-glass-border bg-white/[0.03] text-ink-primary')}>
                  <p>{m.content}</p>
                  <p className="mt-1.5 text-[10px] text-ink-faint">{m.timestamp}</p>
                </div>
              </motion.div>
            ))}
            {send.isPending && (
              <div className="flex items-center gap-2 pl-11 text-xs text-ink-faint">
                <span className="flex gap-1">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-telemetry [animation-delay:-0.3s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-telemetry [animation-delay:-0.15s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-telemetry" />
                </span>
                analyzing telemetry…
              </div>
            )}
            <div ref={endRef} />
          </div>

          <div className="border-t border-glass-border p-4">
            <div className="flex items-center gap-2 rounded-lg border border-glass-border bg-white/[0.03] px-3 py-2 transition-colors focus-within:border-telemetry/50 focus-within:bg-white/[0.06]">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend(input)}
                placeholder="Ask about climate anomalies, risk, or forecasts…"
                className="flex-1 bg-transparent text-sm text-ink-primary placeholder:text-ink-faint focus:outline-none"
              />
              <button onClick={() => handleSend(input)} className="flex h-8 w-8 items-center justify-center rounded-md bg-signal text-void transition-colors hover:bg-signal-glow">
                <Send size={14} />
              </button>
            </div>
          </div>
        </GlassCard>

        <GlassCard>
          <p className="label-eyebrow">Suggested Prompts</p>
          <div className="mt-3 flex flex-col gap-2">
            {suggestedPrompts.map((p) => (
              <button
                key={p}
                onClick={() => handleSend(p)}
                className="rounded-lg border border-glass-border px-3 py-2.5 text-left text-xs text-ink-muted transition-colors hover:border-telemetry/40 hover:text-ink-primary"
              >
                {p}
              </button>
            ))}
          </div>
          {!districtId && (
            <p className="mt-3 flex items-center gap-1.5 text-[11px] text-ink-faint"><Sparkles size={11} /> Pick a district above for grounded answers.</p>
          )}
        </GlassCard>
      </div>
    </AppLayout>
  );
}
