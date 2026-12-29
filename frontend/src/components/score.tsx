import { useEffect, useRef, useState } from 'react';
import * as ProgressBar from '@/components/ui/progress-bar';
import * as ProgressCircle from '@/components/ui/progress-circle';
import { fact, PARTS, type Delivery, type Parts } from '@/lib/feedback';
import { cn } from '@/utils/cn';

/** Count smoothly from the number on screen to the new one. */
function useCount(target: number) {
  const [shown, setShown] = useState(0);
  const latest = useRef(0);
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      latest.current = target;
      setShown(target);
      return;
    }
    const from = latest.current;
    const began = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const done = Math.min(1, Math.max(0, (now - began) / 700));
      latest.current = from + (target - from) * (1 - (1 - done) ** 3);
      setShown(latest.current);
      if (done < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return shown;
}

export function ScoreRing({ value, size = '80', label }: { value: number | null; size?: '80' | '48'; label: string }) {
  const shown = useCount(value ?? 0);
  return (
    <ProgressCircle.Root
      value={shown}
      size={size}
      className='h-fit w-fit shrink-0'
      aria-label={label}
      aria-valuenow={value ?? undefined}
      aria-valuetext={value === null ? 'Not scored yet' : `${value} out of 100`}
    >
      <span className={cn('tabular-nums', size === '80' && 'text-title-h5')}>{value === null ? '–' : Math.round(shown)}</span>
    </ProgressCircle.Root>
  );
}

export function ScoreBars({ parts, delivery }: { parts: Parts; delivery: Delivery | null }) {
  return (
    <ul className='space-y-4'>
      {PARTS.map(({ part, label }) => {
        const value = parts[part];
        const detail = delivery && value !== null ? fact(part, delivery) : null;
        return (
          <li key={part}>
            <div className='mb-1.5 flex justify-between gap-3 text-paragraph-sm'>
              <span>{label}</span>
              <span className='tabular-nums text-text-sub-600'>{value ?? '–'}</span>
            </div>
            <ProgressBar.Root value={value ?? 0} aria-label={label} className='[&>*]:bg-primary-base [&>*]:duration-700' />
            {detail && <p className='mt-1.5 text-paragraph-xs text-text-sub-600'>{detail}</p>}
          </li>
        );
      })}
    </ul>
  );
}
