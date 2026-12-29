import { RiCheckLine } from '@remixicon/react';
import { VoiceRoom } from '@/components/voice-room';
import { learnUrl, type SavedSession } from '@/lib/api';
import { COACH } from '@/lib/looks';
import { cn } from '@/utils/cn';

type Props = { session: SavedSession; onSaved: () => void; onAgain: () => void; onLeave: () => void };

/** Learn mode: talk through a finished conversation with the coach. */
export function LearnSession({ session, ...actions }: Props) {
  return (
    <VoiceRoom
      title={`Lesson: ${session.scene.title}`}
      partner='Coach'
      voice={COACH}
      noun='lesson'
      url={learnUrl(session.id)}
      side={({ lesson }) => (
        <>
          <h2 className='text-label-md'>In this lesson</h2>
          <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>
            Try each one aloud. Ask your coach anything along the way.
          </p>
          <ol className='mt-6 space-y-5'>
            {lesson.points.map((point, index) => {
              const done = index < lesson.at;
              const current = index === lesson.at;
              return (
                <li key={index} aria-current={current ? 'step' : undefined} className='flex gap-3'>
                  <span
                    className={cn(
                      'mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full text-label-xs tabular-nums transition-colors duration-500',
                      done && 'bg-primary-base text-static-white dark:text-static-black',
                      current && 'text-primary-base ring-2 ring-inset ring-primary-base',
                      !done && !current && 'text-text-sub-600 ring-1 ring-inset ring-stroke-soft-200',
                    )}
                  >
                    {done ? <RiCheckLine className='size-3.5' aria-label='Done' /> : index + 1}
                  </span>
                  <div className='min-w-0'>
                    <p className={cn('text-label-sm', !current && 'text-text-sub-600')}>{point.title}</p>
                    {current && <p className='mt-1 text-paragraph-sm text-text-sub-600'>{point.detail}</p>}
                  </div>
                </li>
              );
            })}
          </ol>
        </>
      )}
      {...actions}
    />
  );
}
