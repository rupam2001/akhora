import { ScoreBars, ScoreRing } from '@/components/score';
import { VoiceRoom } from '@/components/voice-room';
import { liveUrl, type Scene } from '@/lib/api';

type Props = { scene: Scene; onSaved: (sessionId: string | null) => void; onAgain: () => void; onLeave: () => void };

const NO_PARTS = { answers: null, grammar: null, pace: null, flow: null, fillers: null };

/** Conversation mode. */
export function LiveSession({ scene, ...actions }: Props) {
  return (
    <VoiceRoom
      title={scene.title}
      partner={scene.partner}
      voice={scene.voice}
      noun='session'
      url={liveUrl(scene.id)}
      side={({ score }) => (
        <>
          <div className='flex items-center gap-4'>
            <ScoreRing value={score?.overall ?? null} label='Live score' />
            <div>
              <h2 className='text-label-sm'>Live score</h2>
              <p className='mt-1 text-paragraph-xs text-text-sub-600'>
                {score ? 'Updates as you talk' : 'Starts after your first sentence'}
              </p>
            </div>
          </div>
          <div className='mt-6'>
            <ScoreBars parts={score?.parts ?? NO_PARTS} delivery={score?.delivery ?? null} />
          </div>
          <h2 className='mt-8 text-label-sm'>Your goal</h2>
          <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>{scene.goal}</p>
          <h2 className='mt-7 text-label-sm'>The scene</h2>
          <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>{scene.scenario}</p>
          <h2 className='mt-7 text-label-sm'>What to practise</h2>
          <ul className='mt-1.5 space-y-1.5 text-paragraph-sm text-text-sub-600'>
            {scene.focus.map((criterion) => (
              <li key={criterion}>{criterion}</li>
            ))}
          </ul>
        </>
      )}
      {...actions}
    />
  );
}
