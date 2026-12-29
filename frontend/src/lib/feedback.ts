export type Part = 'answers' | 'grammar' | 'pace' | 'flow' | 'fillers';
export type Parts = Record<Part, number | null>;

export type Delivery = {
  words: number;
  wpm: number | null;
  pauses: number;
  longest_pause_s: number;
  fillers: number;
  filler_words: Record<string, number>;
};

export type Score = { overall: number | null; parts: Parts; delivery: Delivery };

export type Report =
  | { too_short: true }
  | (Score & {
      too_short: false;
      summary: string | null;
      next_drill: string | null;
      skills: { name: string; score: number; quote: string | null; advice: string }[];
      corrections: { said: string; better: string; sentence: string }[];
    });

export type LessonPoint = { title: string; detail: string };

/** What happens after "End session". */
export type Wrapup = { status: 'none' } | { status: 'working'; percent: number; step: string } | { status: 'too_short' } | { status: 'failed' };

export const PARTS: { part: Part; label: string }[] = [
  { part: 'answers', label: 'Quality of answers' },
  { part: 'grammar', label: 'Grammar' },
  { part: 'pace', label: 'Pace' },
  { part: 'flow', label: 'Flow' },
  { part: 'fillers', label: 'Few filler words' },
];

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`;

/** The measurement behind a score, in words. */
export function fact(part: Part, delivery: Delivery): string | null {
  if (part === 'pace') return delivery.wpm === null ? null : `${delivery.wpm} words a minute`;
  if (part === 'flow') {
    if (delivery.pauses === 0) return 'No long pauses';
    return `${plural(delivery.pauses, 'long pause')}, longest ${delivery.longest_pause_s} s`;
  }
  if (part === 'fillers') {
    if (delivery.fillers === 0) return 'None heard';
    return Object.entries(delivery.filler_words)
      .map(([word, count]) => `“${word}” ${count}×`)
      .join(', ');
  }
  return null;
}
