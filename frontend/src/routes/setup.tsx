import type { ReactNode } from 'react';
import * as Button from '@/components/ui/button';
import * as ProgressBar from '@/components/ui/progress-bar';
import { LoadingWave } from '@/components/loading-wave';
import { ThemeToggle } from '@/components/theme-toggle';
import * as Label from '@/components/ui/label';
import * as Select from '@/components/ui/select';
import { chooseModel, restartVoice, startDownload, type SystemStatus } from '@/lib/api';

function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className='flex h-full flex-col'>
      <header className='flex items-center justify-between px-6 py-4 lg:px-10'>
        <span className='text-label-md'>Akhora</span>
        <ThemeToggle />
      </header>
      <main className='mx-auto w-full max-w-xl flex-1 px-6 pt-[18vh]'>
        <h1 className='script text-balance text-title-h4'>{title}</h1>
        {children}
      </main>
    </div>
  );
}

const body = 'mt-3 text-paragraph-md text-text-sub-600';

/** First run and start-up: download the voice models, then load them. */
export function Setup({ system, onChange }: { system: SystemStatus; onChange: () => void }) {
  const { language, models, voice } = system;
  const recommended = language.options.find((model) => model.role === language.recommended)!;

  if (voice === 'failed')
    return (
      <Page title='The voice engine didn’t start'>
        <p className={body}>Try again first. If it still doesn’t start, the reason is in Library/Logs/Akhora/backend.log in your home folder.</p>
        <Button.Root className='mt-8' onClick={() => restartVoice().then(onChange)}>
          Try again
        </Button.Root>
      </Page>
    );

  if (models.ready)
    return (
      <Page title='Getting the voices ready'>
        <LoadingWave step={system.voice_step} />
      </Page>
    );

  if (models.downloading)
    return (
      <Page title='Downloading the voice models'>
        <ProgressBar.Root color='green' className='mt-8' value={models.done_gb} max={models.total_gb} aria-label='Download progress' />
        <p className='mt-3 text-paragraph-sm tabular-nums text-text-sub-600' role='status'>
          {models.done_gb.toFixed(1)} of {models.total_gb.toFixed(1)} GB. You can close Akhora and carry on later.
        </p>
      </Page>
    );

  return (
    <Page title='Rehearse out loud, privately'>
      <p className={body}>
        Akhora listens and talks using models that run on this computer. Download them once ({models.total_gb.toFixed(1)}{' '}
        GB), and after that it works without the internet.
      </p>
      {!system.enough_memory && (
        <p className='mt-4 text-paragraph-md text-warning-dark'>
          This computer has {system.memory_gb} GB of memory. Akhora needs at least 16 GB to reply without long waits.
        </p>
      )}
      <div className='mt-8 flex flex-col gap-1.5'>
        <Label.Root htmlFor='model'>Conversation model</Label.Root>
        <Select.Root value={language.choice} onValueChange={(role) => chooseModel(role).then(onChange, onChange)}>
          <Select.Trigger id='model'>
            <Select.Value />
          </Select.Trigger>
          <Select.Content>
            <Select.Item value='auto'>Best for this Mac: {recommended.label}</Select.Item>
            {language.options.map((model) => (
              <Select.Item key={model.role} value={model.role}>
                {model.label}, {model.size_gb.toFixed(1)} GB, for {model.min_memory_gb} GB of memory or more
              </Select.Item>
            ))}
          </Select.Content>
        </Select.Root>
      </div>
      {models.error && (
        <p className='mt-4 text-paragraph-md text-error-dark' role='alert'>
          {models.error}
        </p>
      )}
      <Button.Root className='mt-8' onClick={() => startDownload().then(onChange)}>
        {models.done_gb > 0.05 ? 'Continue download' : 'Download models'}
      </Button.Root>
    </Page>
  );
}
