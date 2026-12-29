import { useEffect, useId, useState, type ReactNode } from 'react';
import { RiArrowLeftLine, RiSparklingLine } from '@remixicon/react';
import * as Button from '@/components/ui/button';
import * as Input from '@/components/ui/input';
import * as Label from '@/components/ui/label';
import * as Select from '@/components/ui/select';
import * as Textarea from '@/components/ui/textarea';
import { Confirm } from '@/components/confirm';
import { deleteScene, draftScene, getVoices, saveScene, type Scene, type SceneDraft } from '@/lib/api';

const EMPTY: SceneDraft = {
  title: '',
  partner: '',
  voice: 'af_heart',
  summary: '',
  goal: '',
  scenario: '',
  persona: '',
  focus: ['', '', ''],
};

function Field({ label, hint, children }: { label: string; hint?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div>
      <Label.Root htmlFor={id}>{label}</Label.Root>
      {hint && <p className='mt-0.5 text-paragraph-sm text-text-sub-600'>{hint}</p>}
      <div className='mt-1.5'>{children(id)}</div>
    </div>
  );
}

function Line({ id, value, max, onChange, label }: { id?: string; value: string; max: number; onChange: (value: string) => void; label?: string }) {
  return (
    <Input.Root>
      <Input.Wrapper>
        <Input.Input id={id} aria-label={label} value={value} maxLength={max} onChange={(event) => onChange(event.target.value)} />
      </Input.Wrapper>
    </Input.Root>
  );
}

type Props = { scene: Scene | null; onSaved: () => void; onBack: () => void };

/** Describe a situation, let the model fill in the scene, then change anything. */
export function SceneForm({ scene, onSaved, onBack }: Props) {
  const [draft, setDraft] = useState<SceneDraft | null>(scene?.custom ? scene : null);
  const [wanted, setWanted] = useState('');
  const [busy, setBusy] = useState<'writing' | 'saving' | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [voices, setVoices] = useState<{ id: string; label: string }[]>([]);
  useEffect(() => void getVoices().then(setVoices, () => undefined), []);

  const attempt = async (kind: 'writing' | 'saving', work: () => Promise<void>, failure: string) => {
    setBusy(kind);
    setProblem(null);
    try {
      await work();
    } catch {
      setProblem(failure);
    }
    setBusy(null);
  };

  const write = () =>
    attempt('writing', async () => setDraft(await draftScene(wanted)), 'The scene couldn’t be written. Try again, or fill it in yourself.');

  const set = (change: Partial<SceneDraft>) => setDraft((value) => ({ ...(value ?? EMPTY), ...change }));
  const skills = draft?.focus.map((skill) => skill.trim()).filter(Boolean) ?? [];
  const { focus: _, ...texts } = draft ?? EMPTY;
  const complete = skills.length > 0 && Object.values(texts).every((value) => typeof value !== 'string' || value.trim());

  const save = () =>
    attempt(
      'saving',
      async () => {
        const { title, partner, voice, summary, goal, scenario, persona } = draft!;
        await saveScene({ title, partner, voice, summary, goal, scenario, persona, focus: skills }, scene?.id);
        onSaved();
      },
      'The scene couldn’t be saved. Try again.',
    );

  return (
    <div className='mx-auto max-w-2xl px-6 py-8 lg:px-10'>
      <Button.Root variant='neutral' mode='ghost' size='small' className='-ml-2' onClick={onBack}>
        <Button.Icon as={RiArrowLeftLine} />
        Back
      </Button.Root>
      <h1 className='script mt-4 text-title-h4'>{scene ? 'Edit scene' : 'Create a scene'}</h1>

      {!draft && (
        <form
          className='mt-6'
          onSubmit={(event) => {
            event.preventDefault();
            void write();
          }}
        >
          <Field label='What do you want to practise?' hint='Say who you are, who you’re talking to and what you want from it.'>
            {(id) => (
              <Textarea.Root
                id={id}
                simple
                autoFocus
                rows={4}
                maxLength={2000}
                disabled={busy !== null}
                placeholder='I need to tell my landlord the heating has been broken for three weeks, and ask for money off the rent.'
                value={wanted}
                onChange={(event) => setWanted(event.target.value)}
              />
            )}
          </Field>
          <div className='mt-5 flex flex-wrap gap-3'>
            <Button.Root type='submit' disabled={busy !== null || wanted.trim().length < 3}>
              <Button.Icon as={RiSparklingLine} />
              {busy === 'writing' ? 'Writing your scene' : 'Write my scene'}
            </Button.Root>
            <Button.Root type='button' variant='neutral' mode='ghost' disabled={busy !== null} onClick={() => setDraft(EMPTY)}>
              Fill it in myself
            </Button.Root>
          </div>
        </form>
      )}

      {draft && (
        <form
          className='mt-6 space-y-6'
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          {!scene && wanted && (
            <p className='text-paragraph-md text-text-sub-600'>
              Check that {draft.partner || 'your partner'} plays the right person, then change anything you like.
            </p>
          )}
          <Field label='Title'>{(id) => <Line id={id} max={80} value={draft.title} onChange={(title) => set({ title })} />}</Field>
          <div className='grid gap-6 sm:grid-cols-2'>
            <Field label='Who you’re talking to'>
              {(id) => <Line id={id} max={40} value={draft.partner} onChange={(partner) => set({ partner })} />}
            </Field>
            <Field label='Their voice'>
              {(id) => (
                <Select.Root value={draft.voice} onValueChange={(voice) => set({ voice })}>
                  <Select.Trigger id={id}>
                    <Select.Value />
                  </Select.Trigger>
                  <Select.Content>
                    {voices.map((voice) => (
                      <Select.Item key={voice.id} value={voice.id}>
                        {voice.label}
                      </Select.Item>
                    ))}
                  </Select.Content>
                </Select.Root>
              )}
            </Field>
          </div>
          <Field label='How they behave' hint='Instructions for the AI. Start with “You are”, and say how easy or tough they should be.'>
            {(id) => (
              <Textarea.Root id={id} simple rows={5} maxLength={2000} value={draft.persona} onChange={(event) => set({ persona: event.target.value })} />
            )}
          </Field>
          <Field label='The situation' hint='Shown to you during the conversation.'>
            {(id) => (
              <Textarea.Root id={id} simple rows={3} maxLength={600} value={draft.scenario} onChange={(event) => set({ scenario: event.target.value })} />
            )}
          </Field>
          <Field label='Your goal'>
            {(id) => <Textarea.Root id={id} simple rows={2} maxLength={400} value={draft.goal} onChange={(event) => set({ goal: event.target.value })} />}
          </Field>
          <Field label='Short description' hint='Shown on the scene’s card.'>
            {(id) => <Line id={id} max={200} value={draft.summary} onChange={(summary) => set({ summary })} />}
          </Field>
          <fieldset>
            <legend className='text-label-sm'>Skills to score</legend>
            <div className='mt-1.5 space-y-2'>
              {[...draft.focus, '', ''].slice(0, Math.max(3, draft.focus.length)).map((skill, index) => (
                <Line
                  key={index}
                  label={`Skill ${index + 1}`}
                  max={80}
                  value={skill}
                  onChange={(value) => {
                    const focus = [...draft.focus];
                    while (focus.length <= index) focus.push('');
                    focus[index] = value;
                    set({ focus });
                  }}
                />
              ))}
            </div>
          </fieldset>
          <div className='flex flex-wrap items-center gap-3 border-t border-stroke-soft-200 pt-6'>
            <Button.Root type='submit' disabled={busy !== null || !complete}>
              Save scene
            </Button.Root>
            {!complete && <p className='text-paragraph-sm text-text-sub-600'>Fill in every field to save.</p>}
            {scene && (
              <div className='ml-auto'>
                <Confirm
                  trigger={
                    <Button.Root type='button' variant='error' mode='ghost'>
                      Delete scene
                    </Button.Root>
                  }
                  title='Delete this scene?'
                  text='Sessions you’ve already had stay in your history.'
                  action='Delete scene'
                  onConfirm={() => deleteScene(scene.id).then(onSaved, () => setProblem('The scene couldn’t be deleted. Try again.'))}
                />
              </div>
            )}
          </div>
        </form>
      )}
      {problem && (
        <p role='alert' className='mt-5 text-paragraph-sm text-error-base'>
          {problem}
        </p>
      )}
    </div>
  );
}
