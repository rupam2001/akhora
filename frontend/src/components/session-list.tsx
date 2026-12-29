import { RiArrowRightSLine } from '@remixicon/react';
import { ScoreRing } from '@/components/score';
import type { SessionRow } from '@/lib/api';
import { minutes, when } from '@/lib/format';

export function SessionList({ sessions, onOpen }: { sessions: SessionRow[]; onOpen: (id: string) => void }) {
  return (
    <ul className='divide-y divide-stroke-soft-200 border-y border-stroke-soft-200'>
      {sessions.map((session) => (
        <li key={session.id}>
          <button
            type='button'
            onClick={() => onOpen(session.id)}
            className='flex w-full items-center gap-4 px-2 py-3 text-left outline-none transition-colors hover:bg-bg-weak-50 focus-visible:bg-bg-weak-50 focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary-base'
          >
            <ScoreRing value={session.overall} size='48' label='Overall score' />
            <span className='min-w-0 flex-1'>
              <span className='block truncate text-label-sm'>{session.title}</span>
              <span className='mt-1 block truncate text-paragraph-sm text-text-sub-600'>
                {when(session.started_at)}, {minutes(session.duration_s)} with {session.partner}
              </span>
            </span>
            {session.lessons > 0 && <span className='text-paragraph-sm text-text-sub-600'>Lesson taken</span>}
            <RiArrowRightSLine className='size-5 shrink-0 text-text-soft-400' aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  );
}
