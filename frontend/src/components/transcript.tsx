import type { Turn } from '@/lib/session';
import { cn } from '@/utils/cn';

type Props = { turns: Turn[]; partner: string; live?: boolean; className?: string };

/** The conversation as a script. While live, the newest line is large. */
export function Transcript({ turns, partner, live = false, className }: Props) {
  return (
    <ol className={cn('script flex flex-col gap-7', className)} aria-live={live ? 'polite' : 'off'}>
      {turns.map((turn, index) => (
        <li key={turn.id} className='grid gap-1 sm:grid-cols-[5.5rem_1fr] sm:gap-6'>
          <span
            className={cn(
              'truncate text-label-sm sm:pt-1 sm:text-right',
              turn.speaker === 'you' ? 'text-primary-base' : 'text-text-sub-600',
            )}
          >
            {turn.speaker === 'you' ? 'You' : partner}
          </span>
          <div className='min-w-0'>
            <p
              className={cn(
                'text-pretty',
                live && index === turns.length - 1
                  ? 'text-[1.625rem] leading-9 text-text-strong-950'
                  : 'text-[1.125rem] leading-7 text-text-sub-600',
              )}
            >
              {turn.text}
              {turn.interrupted && '—'}
            </p>
            {turn.interrupted && <p className='mt-1 text-paragraph-xs text-text-sub-600'>You cut in here</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}
