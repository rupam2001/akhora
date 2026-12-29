import { describe, expect, it } from 'vitest';
import type { LanguageModel, SystemStatus } from '@/lib/api';
import { betterModel, modelNote } from '@/lib/models';

const model = (role: string, more: Partial<LanguageModel> = {}): LanguageModel => ({
  role, label: role, size_gb: 3.06, min_memory_gb: 16, fits: true, slow: false, installed: true, seconds: null, ...more,
});
const system = (choice: string, active: string, recommended: string) =>
  ({ language: { choice, active, recommended, options: [model('a'), model('b')] } }) as SystemStatus;

describe('language models', () => {
  it('describes size, memory and speed', () => {
    expect(modelNote(model('a'))).toBe('3.1 GB · for 16 GB of memory or more');
    expect(modelNote(model('a', { seconds: 1.62, slow: true }))).toContain('1.6 s here, too slow');
    expect(modelNote(model('a', { fits: false }))).toContain('too large');
  });
  it('suggests a model only in automatic mode', () => {
    expect(betterModel(system('auto', 'a', 'b'))?.role).toBe('b');
    expect(betterModel(system('auto', 'a', 'a'))).toBeNull();
    expect(betterModel(system('a', 'a', 'b'))).toBeNull();
  });
});
