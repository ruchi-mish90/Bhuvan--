import { ButtonHTMLAttributes, ReactNode } from 'react';
import { cn } from '../../lib/utils';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  icon?: ReactNode;
}

export default function Button({ variant = 'primary', size = 'md', icon, className, children, ...props }: ButtonProps) {
  const base = 'inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-all duration-200 focus-visible:outline-none disabled:opacity-40 disabled:cursor-not-allowed';
  const variants = {
    primary: 'bg-signal text-void hover:bg-signal-glow shadow-glow hover:shadow-[0_0_32px_rgba(255,107,53,0.5)]',
    secondary: 'bg-white/5 border border-glass-borderStrong text-ink-primary hover:bg-white/10 hover:border-telemetry/40',
    ghost: 'text-ink-muted hover:text-ink-primary hover:bg-white/5',
  };
  const sizes = { sm: 'text-xs px-3 py-1.5', md: 'text-sm px-4 py-2.5', lg: 'text-base px-6 py-3.5' };
  return (
    <button className={cn(base, variants[variant], sizes[size], className)} {...props}>
      {icon}
      {children}
    </button>
  );
}
