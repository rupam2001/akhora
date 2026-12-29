import { SessionList } from '@/components/session-list';
import type { SessionRow } from '@/lib/api';

export function History({ sessions, onOpen }: { sessions: SessionRow[]; onOpen: (id: string) => void }) {
  return (
    <div className='mx-auto max-w-3xl px-6 py-10 lg:px-10'>
      <h1 className='script text-title-h4'>History</h1>
      {sessions.length === 0 ? (
        <p className='mt-3 text-paragraph-md text-text-sub-600'>
          Every conversation you have is saved here, with its report. Start one from Scenes.
        </p>
      ) : (
        <div className='mt-8'>
          <SessionList sessions={sessions} onOpen={onOpen} />
        </div>
      )}
    </div>
  );
}
