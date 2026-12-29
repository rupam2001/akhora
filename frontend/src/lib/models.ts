import type { LanguageModel, SystemStatus } from '@/lib/api';

/** Size, memory and measured speed in one line. */
export function modelNote(model: LanguageModel): string {
  const parts = [`${model.size_gb.toFixed(1)} GB`, `for ${model.min_memory_gb} GB of memory or more`];
  if (!model.fits) parts.push('may be too large for this Mac');
  if (model.seconds !== null)
    parts.push(`starts answering in ${model.seconds.toFixed(1)} s here${model.slow ? ', too slow for natural talk' : ''}`);
  return parts.join(' · ');
}

/** A better-suited model that automatic mode would like to use, or null. */
export function betterModel({ language }: SystemStatus): LanguageModel | null {
  if (language.choice !== 'auto' || language.active === language.recommended) return null;
  return language.options.find((model) => model.role === language.recommended) ?? null;
}
