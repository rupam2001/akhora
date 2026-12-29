import { expect, test } from 'vitest';
import { minutes, when } from '@/lib/format';

test('recent sessions read naturally', () => {
  const now = new Date(2026, 11, 29, 9, 0);
  expect(when(new Date(2026, 11, 29, 0, 5).toISOString(), now)).toMatch(/^Today, /);
  expect(when(new Date(2026, 11, 28, 23, 55).toISOString(), now)).toMatch(/^Yesterday, /);
  expect(when(new Date(2026, 11, 20, 12, 0).toISOString(), now)).toMatch(/20/);
  expect(minutes(42.4)).toBe('42 s');
  expect(minutes(150)).toBe('3 min');
});
