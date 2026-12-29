import { useState, type ReactNode } from 'react';
import * as Button from '@/components/ui/button';
import * as ProgressBar from '@/components/ui/progress-bar';
import { chooseModel, downloadModel, type LanguageModel, type SystemStatus } from '@/lib/api';
import { modelNote } from '@/lib/models';

function Tag({ children }: { children: ReactNode }) {
  return (
    <span className='rounded-md bg-primary-alpha-10 px-1.5 py-0.5 text-label-xs text-primary-base'>{children}</span>
  );
}

function Row({ title, tags, note, children }: { title: string; tags?: ReactNode; note: string; children: ReactNode }) {
  return (
    <li className='flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-5'>
      <div className='min-w-0 flex-1 basis-72'>
        <h3 className='flex flex-wrap items-center gap-2 text-label-md'>
          {title}
          {tags}
        </h3>
        <p className='mt-1 text-paragraph-sm text-text-sub-600'>{note}</p>
      </div>
      {children}
    </li>
  );
}

export function Settings({ system, onChange }: { system: SystemStatus; onChange: () => void }) {
  const [failed, setFailed] = useState(false);
  const { language, models } = system;
  const automatic = language.choice === 'auto';
  const recommended = language.options.find((model) => model.role === language.recommended)!;
  const act = (request: Promise<unknown>) => {
    setFailed(false);
    request.catch(() => setFailed(true)).finally(onChange);
  };

  const action = (model: LanguageModel) => {
    if (model.role === language.active && !automatic) return null;
    if (!model.installed)
      return (
        <Button.Root
          variant='neutral'
          mode='stroke'
          size='small'
          disabled={models.downloading}
          aria-label={`Download the ${model.label} model`}
          onClick={() => act(downloadModel(model.role))}
        >
          Download
        </Button.Root>
      );
    return (
      <Button.Root
        variant='neutral'
        mode='stroke'
        size='small'
        aria-label={`Always use the ${model.label} model`}
        onClick={() => act(chooseModel(model.role))}
      >
        Always use
      </Button.Root>
    );
  };

  return (
    <div className='mx-auto max-w-3xl px-6 py-10 lg:px-10'>
      <h1 className='script text-title-h4'>Settings</h1>
      <h2 className='mt-10 text-label-lg'>Conversation model</h2>
      <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>
        Larger models follow you better but take longer to reply. Changing it restarts the voice engine, which takes about
        20 seconds.
      </p>

      <ul className='mt-4 divide-y divide-stroke-soft-200 border-y border-stroke-soft-200'>
        <Row
          title='Automatic'
          tags={automatic && <Tag>On</Tag>}
          note={`Uses the largest model that fits this Mac’s ${system.memory_gb} GB of memory and replies in time. Checked again as you talk.`}
        >
          {automatic && recommended.installed && language.active !== recommended.role && (
            <Button.Root size='small' onClick={() => act(chooseModel('auto'))}>
              Switch to {recommended.label}
            </Button.Root>
          )}
          {!automatic && (
            <Button.Root variant='neutral' mode='stroke' size='small' onClick={() => act(chooseModel('auto'))}>
              Turn on
            </Button.Root>
          )}
        </Row>
        {language.options.map((model) => (
          <Row
            key={model.role}
            title={model.label}
            tags={
              <>
                {model.role === language.active && <Tag>In use</Tag>}
                {model.role === language.recommended && <Tag>Best for this Mac</Tag>}
              </>
            }
            note={modelNote(model)}
          >
            {action(model)}
          </Row>
        ))}
      </ul>

      {models.downloading && (
        <div className='mt-6'>
          <ProgressBar.Root color='green' value={models.done_gb} max={models.total_gb} aria-label='Download progress' />
          <p className='mt-2 text-paragraph-sm tabular-nums text-text-sub-600' role='status'>
            {models.done_gb.toFixed(1)} of {models.total_gb.toFixed(1)} GB. You can keep using Akhora.
          </p>
        </div>
      )}
      {(models.error || failed) && (
        <p className='mt-4 text-paragraph-sm text-error-dark' role='alert'>
          {models.error ?? 'That didn’t work. Try again.'}
        </p>
      )}
    </div>
  );
}
