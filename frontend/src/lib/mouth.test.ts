import { describe, expect, it } from 'vitest';
import { readMouth } from '@/lib/mouth';

const HZ = 31.25;
const samples = (loudness: number) => new Float32Array(512).fill(loudness);
/** A spectrum with the given decibels in the low, middle and front bands. */
const sound = (low: number, middle: number, front: number) =>
  Float32Array.from({ length: 256 }, (_, bin) => {
    const hz = bin * HZ;
    return hz < 500 ? low : hz < 1200 ? middle : hz >= 1800 && hz < 3500 ? front : -100;
  });

describe('readMouth', () => {
  it('closes in silence', () => {
    expect(readMouth(samples(0.001), sound(-30, -30, -30), HZ).open).toBe(0);
  });
  it('opens more for open vowels and louder speech', () => {
    const ah = readMouth(samples(0.05), sound(-30, -32, -50), HZ);
    const ee = readMouth(samples(0.05), sound(-30, -45, -50), HZ);
    expect(ah.open).toBeGreaterThan(ee.open + 0.2);
    expect(readMouth(samples(0.02), sound(-30, -32, -50), HZ).open).toBeLessThan(ah.open);
  });
  it('spreads for bright sounds, rounds for dark ones, and stays in range', () => {
    expect(readMouth(samples(0.05), sound(-30, -45, -40), HZ).wide).toBeGreaterThan(0.5);
    expect(readMouth(samples(0.05), sound(-30, -45, -75), HZ).wide).toBe(-1);
    expect(readMouth(samples(1), sound(-90, 0, 0), HZ).open).toBeLessThanOrEqual(1);
  });
  it('survives digital silence in the spectrum', () => {
    const { open, wide } = readMouth(samples(0.05), new Float32Array(256).fill(-Infinity), HZ);
    expect(Number.isFinite(open) && Number.isFinite(wide)).toBe(true);
  });
});
