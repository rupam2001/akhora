import { useEffect, useRef, type ReactNode } from 'react';
import { RiMicLine, RiMicOffLine, RiPauseLine, RiPlayLine } from '@remixicon/react';
import * as Button from '@/components/ui/button';
import * as Kbd from '@/components/ui/kbd';
import * as ProgressBar from '@/components/ui/progress-bar';
import { Face } from '@/components/face';
import { ScoreRing } from '@/components/score';
import { PaceSlider } from '@/components/pace-slider';
import { ThemeToggle } from '@/components/theme-toggle';
import { Transcript } from '@/components/transcript';
import { TurnRibbon } from '@/components/turn-ribbon';
import type { LessonPoint, Score, Wrapup } from '@/lib/feedback';
import type { Phase } from '@/lib/session';
import { useLiveSession } from '@/lib/use-live-session';
import { cn } from '@/utils/cn';

type Props = {
  title: string;
  partner: string;
  voice: string;
  noun: 'session' | 'lesson';
  url: string;
  side: (state: { score: Score | null; lesson: { points: LessonPoint[]; at: number } }) => ReactNode;
  onSaved: (sessionId: string | null) => void;
  onAgain: () => void;
  onLeave: () => void;
};

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

function statusText(phase: Phase, muted: boolean, partner: string) {
  if (phase === 'ended') return 'Finished';
  if (phase === 'paused') return 'Paused';
  if (phase === 'connecting') return `${partner} is joining`;
  if (phase === 'thinking') return `${partner} is thinking`;
  if (phase === 'speaking') return `${partner} is speaking. Talk to cut in.`;
  return muted ? 'You’re muted' : 'Listening to you';
}

function WrapupNote({ state, noun }: { state: Wrapup; noun: Props['noun'] }) {
  if (state.status === 'none') return null;
  if (state.status === 'working')
    return (
      <>
        <h2 className='text-title-h5'>{noun === 'session' ? 'Reviewing your session' : 'Saving your lesson'}</h2>
        <ProgressBar.Root
          value={Math.max(4, state.percent)}
          aria-label='Progress'
          className='mt-6 [&>*]:bg-primary-base [&>*]:duration-1000'
        />
        <p className='mt-3 text-paragraph-sm text-text-sub-600' aria-live='polite'>
          {state.step}
        </p>
      </>
    );
  return (
    <>
      <h2 className='text-title-h5'>{state.status === 'too_short' ? 'Nothing to save yet' : 'That didn’t finish'}</h2>
      <p className='mt-2 text-paragraph-md text-text-sub-600'>
        {state.status === 'too_short'
          ? 'We didn’t hear you say anything. Check your microphone, then try again.'
          : 'Your conversation is saved. You can open it from History.'}
      </p>
    </>
  );
}

/** The screen for any spoken conversation: practice or lesson. */
export function VoiceRoom({ title, partner, voice, noun, url, side, onSaved, onAgain, onLeave }: Props) {
  const { turns, phase, muted, error, seconds, score, wrapup, lesson, pace, changePace, toggleMute, togglePause, end, level, mouth, heard } = useLiveSession(
    url,
    onSaved,
  );
  const endRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  const over = phase === 'ended';

  useEffect(() => {
    if (over) mainRef.current?.scrollTo({ top: 0 });
    else endRef.current?.scrollIntoView({ block: 'end' });
  }, [turns, over]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing = (event.target as HTMLElement).closest('button, input, textarea, [role=tab]');
      if (over || event.repeat || event.metaKey || event.ctrlKey || event.altKey) return;
      if (event.key === 'm') toggleMute();
      if (event.key === ' ' && !typing) {
        event.preventDefault();
        togglePause();
      }
    };
    addEventListener('keydown', onKey);
    return () => removeEventListener('keydown', onKey);
  }, [over, toggleMute, togglePause]);

  return (
    <div className='flex h-full min-h-0 flex-col bg-bg-white-0'>
      <header className='flex items-center justify-between gap-4 px-6 py-4 lg:px-10'>
        <h1 className='truncate text-label-md'>{title}</h1>
        <div className='flex shrink-0 items-center gap-4'>
          {!over && <PaceSlider partner={partner} pace={pace} onChange={changePace} />}
          <span className='text-paragraph-sm tabular-nums text-text-sub-600'>{clock(seconds)}</span>
          {!over && noun === 'session' && (
            <div className='lg:hidden'>
              <ScoreRing value={score?.overall ?? null} size='48' label='Live score' />
            </div>
          )}
          <ThemeToggle />
        </div>
      </header>

      <div className='flex min-h-0 flex-1'>
        <div className='flex min-w-0 flex-1 flex-col'>
          {!over && (
            <Face
              voice={voice}
              name={partner}
              phase={phase}
              mouth={mouth}
              heard={heard}
              className='mx-auto mt-2 size-[clamp(7rem,32vh,18rem)] shrink-0'
            />
          )}
          <main
            ref={mainRef}
            className='flex min-h-0 flex-1 flex-col overflow-y-auto px-6 lg:px-10'
            aria-label='Transcript'
            tabIndex={0}
          >
            {over && (
              <div className='mx-auto w-full max-w-3xl pb-10 pt-10'>
                <WrapupNote state={wrapup} noun={noun} />
              </div>
            )}
            <Transcript
              turns={turns}
              partner={partner}
              live={!over}
              className={cn('mx-auto w-full max-w-3xl', over ? 'pb-10' : 'flex-1 justify-end py-8')}
            />
            <div ref={endRef} />
          </main>
        </div>
        {!over && (
          <aside className='hidden w-72 shrink-0 overflow-y-auto border-l border-stroke-soft-200 px-6 py-8 lg:block xl:w-80 xl:px-7'>
            {side({ score, lesson })}
          </aside>
        )}
      </div>

      <footer className='border-t border-stroke-soft-200 bg-bg-weak-50 px-6 py-4 lg:px-10'>
        <div className='flex flex-wrap items-center gap-x-8 gap-y-4'>
          <p role='status' className='w-full text-label-sm sm:w-72'>
            {error ?? statusText(phase, muted, partner)}
          </p>
          <div className='min-w-32 flex-1'>
            <TurnRibbon active={!over && phase !== 'paused'} level={level} />
          </div>
          {over ? (
            wrapup.status !== 'working' && (
              <div className='flex items-center gap-2'>
                <Button.Root variant='neutral' mode='stroke' onClick={onLeave}>
                  Close
                </Button.Root>
                <Button.Root autoFocus onClick={onAgain}>
                  Try again
                </Button.Root>
              </div>
            )
          ) : (
            <div className='flex items-center gap-2'>
              <Button.Root
                variant='neutral'
                mode='stroke'
                aria-pressed={muted}
                aria-keyshortcuts='m'
                onClick={toggleMute}
              >
                <Button.Icon as={muted ? RiMicOffLine : RiMicLine} />
                {muted ? 'Unmute' : 'Mute'}
                <Kbd.Root className='hidden lg:flex'>M</Kbd.Root>
              </Button.Root>
              <Button.Root variant='neutral' mode='stroke' aria-keyshortcuts='Space' onClick={togglePause}>
                <Button.Icon as={phase === 'paused' ? RiPlayLine : RiPauseLine} />
                {phase === 'paused' ? 'Resume' : 'Pause'}
                <Kbd.Root className='hidden lg:flex'>Space</Kbd.Root>
              </Button.Root>
              <Button.Root variant='error' mode='lighter' className='text-error-dark' onClick={end}>
                End {noun}
              </Button.Root>
            </div>
          )}
        </div>
      </footer>
    </div>
  );
}
