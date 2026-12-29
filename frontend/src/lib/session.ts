import type { SavedTurn } from '@/lib/api';
import type { LessonPoint } from '@/lib/feedback';

export type Phase = 'connecting' | 'listening' | 'speaking' | 'thinking' | 'paused' | 'ended';

export type Turn = {
  id: string;
  speaker: 'you' | 'partner';
  text: string;
  interrupted?: boolean;
};

export type ServerEvent = {
  type: string;
  item_id?: string;
  delta?: string;
  transcript?: string;
  item?: { id: string; role?: string; content?: { transcript?: string; text?: string }[] };
  error?: { message?: string };
  percent?: number;
  step?: string;
  session_id?: string | null;
  points?: LessonPoint[];
  index?: number;
};

const SNAPSHOT = 'speech_to_speech.input_audio_transcription.snapshot';

function put(turns: Turn[], id: string, speaker: Turn['speaker'], change: (text: string) => string): Turn[] {
  const known = turns.find((turn) => turn.id === id);
  if (known) return turns.map((turn) => (turn === known ? { ...turn, text: change(turn.text) } : turn));
  const text = change('');
  return text.trim() ? [...turns, { id, speaker, text }] : turns;
}

/** Apply one server event to the transcript. */
export function updateTurns(turns: Turn[], event: ServerEvent): Turn[] {
  const id = event.item_id;
  switch (event.type) {
    case SNAPSHOT:
      return id && event.transcript ? put(turns, id, 'you', () => event.transcript!) : turns;
    case 'conversation.item.input_audio_transcription.completed':
      if (!id) return turns;
      // Nothing was said after all, such as a cough.
      if (!event.transcript?.trim()) return turns.filter((turn) => turn.id !== id);
      return put(turns, id, 'you', () => event.transcript!.trim());
    case 'response.output_audio_transcript.delta': {
      if (!id || turns.some((turn) => turn.id === id && turn.interrupted)) return turns;
      return put(turns, id, 'partner', (text) => text + (event.delta ?? ''));
    }
    case 'conversation.item.retrieved': {
      // Sent after an interruption: only the words that were actually heard.
      const heard = event.item?.content?.map((part) => part.transcript ?? part.text ?? '').join('').trim();
      if (!heard) return turns.filter((turn) => turn.id !== event.item?.id);
      return turns.map((turn) => (turn.id === event.item?.id ? { ...turn, text: heard } : turn));
    }
    default:
      return turns;
  }
}

export const markInterrupted = (turns: Turn[], id: string) =>
  turns.map((turn) => (turn.id === id ? { ...turn, interrupted: true } : turn));

export const fromSaved = (turns: SavedTurn[]): Turn[] =>
  turns.map((turn, index) => ({
    id: String(index),
    speaker: turn.speaker === 'user' ? 'you' : 'partner',
    text: turn.text,
    interrupted: turn.interrupted,
  }));
