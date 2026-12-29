import { useCallback, useEffect, useState } from 'react';
import { RiArrowLeftLine, RiDeleteBinLine, RiGraduationCapLine } from '@remixicon/react';
import * as Button from '@/components/ui/button';
import { Confirm } from '@/components/confirm';
import { SessionReport } from '@/components/session-report';
import { Transcript } from '@/components/transcript';
import { deleteSession, getSession, makeReport, type SavedSession } from '@/lib/api';
import { minutes, when } from '@/lib/format';
import { fromSaved } from '@/lib/session';

type Props = {
  id: string;
  /** Scenes that still exist, and so can be practised again. */
  sceneIds: string[];
  onAgain: (sceneId: string) => void;
  onLearn: (session: SavedSession) => void;
  onBack: () => void;
  onDeleted: () => void;
};

export function SessionPage({ id, sceneIds, onAgain, onLearn, onBack, onDeleted }: Props) {
  const [session, setSession] = useState<SavedSession | null>(null);
  const [making, setMaking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const load = useCallback(
    () => getSession(id).then(setSession, () => setProblem('This session couldn’t be opened.')),
    [id],
  );
  useEffect(() => void load(), [load]);

  const create = async () => {
    setMaking(true);
    setProblem(null);
    try {
      await makeReport(id);
      await load();
    } catch {
      setProblem('The report couldn’t be made. Try again in a moment.');
    }
    setMaking(false);
  };

  const report = session?.report ?? null;
  return (
    <div className='mx-auto max-w-3xl px-6 py-8 lg:px-10'>
      <Button.Root variant='neutral' mode='ghost' size='small' className='-ml-2' onClick={onBack}>
        <Button.Icon as={RiArrowLeftLine} />
        Back
      </Button.Root>

      {session && (
        <>
          <div className='mt-4 flex flex-wrap items-end justify-between gap-4'>
            <div>
              <h1 className='script text-title-h4'>{session.scene.title}</h1>
              <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>
                {when(session.started_at)}, {minutes(session.duration_s)} with {session.scene.partner}
              </p>
            </div>
            <Confirm
              trigger={
                <Button.Root variant='neutral' mode='ghost' size='small'>
                  <Button.Icon as={RiDeleteBinLine} />
                  Delete
                </Button.Root>
              }
              title='Delete this session?'
              text='The transcript, report and lessons are removed from this computer. You can’t undo this.'
              action='Delete session'
              onConfirm={() =>
                deleteSession(id).then(onDeleted, () => setProblem('The session couldn’t be deleted. Try again.'))
              }
            />
          </div>

          <div className='mt-6 flex flex-wrap gap-3 border-b border-stroke-soft-200 pb-8'>
            {report && !report.too_short && (
              <Button.Root onClick={() => onLearn(session)}>
                <Button.Icon as={RiGraduationCapLine} />
                Go through it with your coach
              </Button.Root>
            )}
            {!report && (
              <Button.Root disabled={making} onClick={create}>
                {making ? 'Reviewing the session' : 'Create the report'}
              </Button.Root>
            )}
            {sceneIds.includes(session.scene_id) && (
              <Button.Root variant='neutral' mode='stroke' onClick={() => onAgain(session.scene_id)}>
                Practise again
              </Button.Root>
            )}
          </div>

          {report && (
            <div className='mt-8'>
              <SessionReport report={report} />
            </div>
          )}

          {session.lessons.length > 0 && (
            <section className='mt-14 border-t border-stroke-soft-200 pt-8'>
              <h2 className='text-label-md'>Lessons</h2>
              {session.lessons.map((lesson) => (
                <details key={lesson.id} className='mt-3'>
                  <summary className='cursor-pointer text-paragraph-sm text-text-sub-600'>
                    {when(lesson.started_at)}, {minutes(lesson.duration_s)}
                  </summary>
                  <Transcript turns={fromSaved(lesson.turns)} partner='Coach' className='py-6' />
                </details>
              ))}
            </section>
          )}

          <section className='mt-14 border-t border-stroke-soft-200 pt-8'>
            <h2 className='mb-6 text-label-md'>Transcript</h2>
            <Transcript turns={fromSaved(session.turns)} partner={session.scene.partner} />
          </section>
        </>
      )}
      {problem && (
        <p role='alert' className='mt-6 text-paragraph-sm text-error-base'>
          {problem}
        </p>
      )}
    </div>
  );
}
