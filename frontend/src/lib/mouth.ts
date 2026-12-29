/** How the mouth looks at one moment. open: 0 to 1. wide: -1 (round, "oo") to 1 (spread, "ee"). */
export type Mouth = { open: number; wide: number };

export const CLOSED: Mouth = { open: 0, wide: 0 };

const between = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

/**
 * Read the mouth from sound. Open vowels ("ah") carry more energy around 500 to 1200 Hz than close ones
 * ("ee", "oo"), and spread vowels carry more around 1800 to 3500 Hz. The numbers were measured on Kokoro's voices.
 */
export function readMouth(samples: Float32Array, decibels: Float32Array, hzPerBin: number): Mouth {
  const loudness = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
  if (loudness < 0.008) return CLOSED;
  const energy = (from: number, to: number) => {
    let sum = 1e-12;
    for (let bin = Math.ceil(from / hzPerBin); bin < Math.min(decibels.length, to / hzPerBin); bin++)
      sum += 10 ** (decibels[bin] / 10);
    return sum;
  };
  const low = energy(150, 500);
  const middle = energy(500, 1200);
  const front = energy(1800, 3500);
  const vowel = between((10 * Math.log10(middle / low) + 12) / 10, 0, 1);
  const loud = between((loudness - 0.008) / 0.06, 0, 1) ** 0.7;
  return {
    open: loud * (0.35 + 0.65 * vowel),
    wide: between((10 * Math.log10(front / (low + middle)) + 20) / 8, -1, 1),
  };
}
