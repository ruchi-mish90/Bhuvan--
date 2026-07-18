import { useEffect, useRef } from 'react';
import { useMotionValue, useTransform, animate } from 'framer-motion';

/**
 * Smoothly counts up/down to a new numeric value whenever it changes,
 * instead of the number just snapping in place. Purely presentational --
 * doesn't touch what data is fetched or shown, just how the (real) value
 * transitions on screen. Falls back to rendering the value as plain text
 * immediately if it isn't a finite number (e.g. '—' while loading), so
 * loading placeholders are never animated as if they were 0.
 */
export default function AnimatedNumber({
  value,
  decimals = 0,
  duration = 0.6,
}: {
  value: number | string;
  decimals?: number;
  duration?: number;
}) {
  const numeric = typeof value === 'number' ? value : parseFloat(value);
  const isAnimatable = Number.isFinite(numeric);

  const motionValue = useMotionValue(isAnimatable ? numeric : 0);
  const rounded = useTransform(motionValue, (v) => v.toFixed(decimals));
  const spanRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!isAnimatable) return;
    const controls = animate(motionValue, numeric, { duration, ease: [0.16, 1, 0.3, 1] });
    return controls.stop;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [numeric, isAnimatable]);

  useEffect(() => {
    if (!isAnimatable) return;
    return rounded.on('change', (v) => {
      if (spanRef.current) spanRef.current.textContent = v;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAnimatable]);

  if (!isAnimatable) return <span>{value}</span>;
  return <span ref={spanRef}>{numeric.toFixed(decimals)}</span>;
}
