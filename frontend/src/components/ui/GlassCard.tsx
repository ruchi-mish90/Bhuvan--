import { HTMLAttributes, ReactNode } from 'react';
import { motion } from 'framer-motion';
import { cn } from '../../lib/utils';

interface GlassCardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  hud?: boolean;
  className?: string;
  delay?: number;
}

export default function GlassCard({ children, hud = true, className, delay = 0, ...props }: GlassCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-40px' }}
      transition={{ duration: 0.5, delay, ease: [0.16, 1, 0.3, 1] }}
      className={cn(
        'glass-panel rounded-xl p-5',
        hud && 'hud-corners',
        className
      )}
      {...(props as any)}
    >
      {children}
    </motion.div>
  );
}
