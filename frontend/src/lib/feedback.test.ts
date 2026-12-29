import { expect, test } from 'vitest';
import { fact, type Delivery } from '@/lib/feedback';

const delivery: Delivery = { words: 90, wpm: 132, pauses: 1, longest_pause_s: 2.4, fillers: 3, filler_words: { um: 2, 'you know': 1 } };

test('measurements read as plain sentences', () => {
  expect(fact('pace', delivery)).toBe('132 words a minute');
  expect(fact('flow', delivery)).toBe('1 long pause, longest 2.4 s');
  expect(fact('flow', { ...delivery, pauses: 0 })).toBe('No long pauses');
  expect(fact('fillers', delivery)).toBe('“um” 2×, “you know” 1×');
  expect(fact('grammar', delivery)).toBeNull();
});
