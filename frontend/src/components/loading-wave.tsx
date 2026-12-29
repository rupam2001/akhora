import { useEffect, useState } from 'react';
import type { SystemStatus } from '@/lib/api';

const BARS = 48;

// How far the wave fills during each step, matched to how long the steps take.
const STEPS = {
  waiting: { until: 20, label: 'Starting up' },
  hearing: { until: 45, label: 'Loading speech recognition' },
  thinking: { until: 80, label: 'Loading the conversation model' },
  speaking: { until: 98, label: 'Loading the voices' },
};

const height = (index: number) => 18 + 82 * Math.abs(Math.sin(index / 2.3) * Math.sin(index / 7.1 + 0.6));

/** Fills like a voice recording as each part of the engine loads. */
export function LoadingWave({ step }: { step: SystemStatus['voice_step'] }) {
  const { until, label } = STEPS[step ?? 'waiting'];
  const [progress, setProgress] = useState(0);

  // Ease towards the end of the current step without claiming to have reached it.
  useEffect(() => {
    const timer = setInterval(() => setProgress((value) => value + (until - value) * 0.035), 100);
    return () => clearInterval(timer);
  }, [until]);

  return (
    <div className='mt-10'>
      <div
        role='progressbar'
        aria-label='Getting the voices ready'
        aria-valuenow={Math.round(progress)}
        className='flex h-16 items-center justify-between'
      >
        {Array.from({ length: BARS }, (_, index) => (
          <span
            key={index}
            className='loading-bar w-1 rounded-full transition-colors duration-500'
            style={{
              height: `${height(index)}%`,
              animationDelay: `${index * -90}ms`,
              background: index / BARS < progress / 100 ? 'var(--primary-base)' : 'var(--bg-soft-200)',
            }}
          />
        ))}
      </div>
      <p className='mt-6 text-paragraph-sm text-text-sub-600' role='status'>
        {label}
      </p>
    </div>
  );
}
