import { RiAddLine, RiEditLine } from '@remixicon/react';
import * as Button from '@/components/ui/button';
import * as CompactButton from '@/components/ui/compact-button';
import { SessionList } from '@/components/session-list';
import type { LanguageModel, Scene, SessionRow } from '@/lib/api';
import { when } from '@/lib/format';

type Props = {
  scenes: Scene[];
  sessions: SessionRow[];
  better: LanguageModel | null;
  onSettings: () => void;
  onStart: (scene: Scene) => void;
  onCreate: () => void;
  onEdit: (scene: Scene) => void;
  onOpen: (sessionId: string) => void;
  onHistory: () => void;
};

const SHOWN = 10;

/** One bar for each past session, oldest first. */
function Trend({ sessions }: { sessions: SessionRow[] }) {
  const scored = sessions.filter((session) => session.overall !== null);
  if (scored.length === 0)
    return (
      <p className='text-paragraph-sm text-text-sub-600'>{sessions.length ? 'Practised, not scored yet' : 'Not practised yet'}</p>
    );
  const recent = scored.slice(0, SHOWN).reverse();
  return (
    <div className='flex items-end justify-between gap-4'>
      <p className='text-paragraph-sm text-text-sub-600'>
        Last score <span className='text-label-sm tabular-nums text-text-strong-950'>{scored[0].overall}</span>
      </p>
      {recent.length > 1 && <div
        role='img'
        aria-label={`Scores, oldest first: ${recent.map((session) => session.overall).join(', ')}`}
        className='flex h-8 items-end gap-0.5'
      >
        {recent.map((session) => (
          <span key={session.id} title={`${session.overall}, ${when(session.started_at)}`} className='flex h-full w-2 items-end'>
            <span className='w-full rounded-t bg-primary-base' style={{ height: `${Math.max(6, session.overall!)}%` }} />
          </span>
        ))}
      </div>}
    </div>
  );
}

export function Home({ scenes, sessions, better, onSettings, onStart, onCreate, onEdit, onOpen, onHistory }: Props) {
  return (
    <div className='mx-auto max-w-6xl px-6 py-10 lg:px-10'>
      <div className='flex flex-wrap items-end justify-between gap-4'>
        <div>
          <h1 className='script text-balance text-title-h4'>What would you like to rehearse?</h1>
          <p className='mt-2 text-paragraph-md text-text-sub-600'>Speak naturally. Everything stays on this computer.</p>
        </div>
        <Button.Root variant='neutral' mode='stroke' onClick={onCreate}>
          <Button.Icon as={RiAddLine} />
          Create a scene
        </Button.Root>
      </div>

      {better && (
        <div className='mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-bg-weak-50 px-4 py-3'>
          <p className='text-paragraph-sm text-text-sub-600'>The {better.label} conversation model suits this Mac better.</p>
          <Button.Root variant='neutral' mode='ghost' size='small' onClick={onSettings}>
            See settings
          </Button.Root>
        </div>
      )}

      <ul className='mt-8 grid gap-5 sm:grid-cols-2 xl:grid-cols-3'>
        {scenes.map((scene) => (
          <li key={scene.id} className='flex flex-col rounded-2xl p-5 ring-1 ring-inset ring-stroke-soft-200'>
            <div className='flex items-start justify-between gap-3'>
              <h2 className='min-w-0 break-words text-label-lg'>{scene.title}</h2>
              {scene.custom && (
                <CompactButton.Root variant='ghost' aria-label={`Edit ${scene.title}`} onClick={() => onEdit(scene)}>
                  <CompactButton.Icon as={RiEditLine} />
                </CompactButton.Root>
              )}
            </div>
            <p className='mb-6 mt-1.5 line-clamp-3 text-paragraph-sm text-text-sub-600'>{scene.summary}</p>
            <div className='mt-auto space-y-4'>
              <Trend sessions={sessions.filter((session) => session.scene_id === scene.id)} />
              <Button.Root className='w-full' onClick={() => onStart(scene)}>
                <span className='truncate'>Talk to {scene.partner}</span>
              </Button.Root>
            </div>
          </li>
        ))}
      </ul>

      {sessions.length > 0 && (
        <section className='mt-12'>
          <div className='mb-4 flex items-center justify-between gap-4'>
            <h2 className='text-label-lg'>Recent sessions</h2>
            {sessions.length > 4 && (
              <Button.Root variant='neutral' mode='ghost' size='small' onClick={onHistory}>
                See all {sessions.length}
              </Button.Root>
            )}
          </div>
          <SessionList sessions={sessions.slice(0, 4)} onOpen={onOpen} />
        </section>
      )}
    </div>
  );
}
