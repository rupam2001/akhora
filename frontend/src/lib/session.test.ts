import { describe, expect, it } from 'vitest';
import { markInterrupted, updateTurns, type ServerEvent, type Turn } from './session';

const play = (events: ServerEvent[], turns: Turn[] = []) => events.reduce(updateTurns, turns);
const reply = (delta: string): ServerEvent => ({ type: 'response.output_audio_transcript.delta', item_id: 'a', delta });

describe('updateTurns', () => {
  it('replaces live guesses with the final words', () => {
    const turns = play([
      { type: 'speech_to_speech.input_audio_transcription.snapshot', item_id: 'u', transcript: 'I let a' },
      { type: 'conversation.item.input_audio_transcription.completed', item_id: 'u', transcript: ' I led a team. ' },
    ]);
    expect(turns).toEqual([{ id: 'u', speaker: 'you', text: 'I led a team.' }]);
  });

  it('drops a turn where nothing was said', () => {
    const turns = play([
      { type: 'speech_to_speech.input_audio_transcription.snapshot', item_id: 'u', transcript: 'Hm' },
      { type: 'conversation.item.input_audio_transcription.completed', item_id: 'u', transcript: '' },
    ]);
    expect(turns).toEqual([]);
  });

  it('keeps only the heard words after an interruption', () => {
    let turns = play([reply('Tell me more. '), reply('What happened next?')]);
    turns = markInterrupted(turns, 'a');
    turns = play(
      [
        reply(' And then?'),
        { type: 'conversation.item.retrieved', item: { id: 'a', content: [{ transcript: 'Tell me' }] } },
      ],
      turns,
    );
    expect(turns).toEqual([{ id: 'a', speaker: 'partner', text: 'Tell me', interrupted: true }]);
  });

  it('removes a reply that was cut before any of it was heard', () => {
    const turns = play([{ type: 'conversation.item.retrieved', item: { id: 'a', content: [{ transcript: '' }] } }], play([reply('Hello')]));
    expect(turns).toEqual([]);
  });
});
