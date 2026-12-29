import { useEffect, useId, useRef } from 'react';
import { lookFor, type Hair, type Look } from '@/lib/looks';
import { CLOSED, type Mouth } from '@/lib/mouth';
import type { Phase } from '@/lib/session';
import { cn } from '@/utils/cn';

const HAIR_BACK: Partial<Record<Hair, string>> = {
  long: 'M100 38C58 38 54 74 56 104C57 130 52 150 46 164C62 172 82 168 88 160L112 160C118 168 138 172 154 164C148 150 143 130 144 104C146 74 142 38 100 38Z',
  waves:
    'M100 38C64 36 54 62 57 82C46 92 58 104 50 116C44 130 58 136 56 148C66 160 84 156 90 150L110 150C116 156 134 160 144 148C142 136 156 130 150 116C142 104 154 92 143 82C146 62 136 36 100 38Z',
  bob: 'M100 38C62 38 54 66 55 92C56 112 54 124 58 134C70 142 84 138 90 132L110 132C116 138 130 142 142 134C146 124 144 112 145 92C146 66 138 38 100 38Z',
};

const HAIR_FRONT: Record<Hair, string> = {
  crop: 'M64 88C58 50 78 40 100 40C122 40 142 50 136 88C134 78 132 72 128 66C112 60 88 60 72 66C68 72 66 78 64 88Z',
  swept: 'M64 90C56 60 66 42 88 40C104 32 134 36 138 58C140 70 138 80 136 90C134 80 132 74 127 68C110 70 92 66 82 58C78 66 68 74 64 90Z',
  curls:
    'M63 88C54 82 54 70 61 66C56 54 66 46 74 48C78 36 92 34 99 41C108 33 122 36 126 48C136 46 144 56 139 66C146 71 146 83 137 88C135 80 133 75 128 71C122 74 116 70 112 66C106 72 98 70 95 66C89 72 82 72 78 68C70 73 66 78 63 88Z',
  long: 'M62 98C56 56 76 38 100 38C124 38 144 56 138 98C136 80 126 66 101 52C78 66 64 80 62 98Z',
  waves: 'M62 96C54 58 74 38 98 38C126 36 146 56 138 96C135 80 126 70 112 56C100 68 74 70 62 96Z',
  bob: 'M61 104C54 58 74 38 100 38C126 38 146 58 139 104C136 92 134 82 130 72C110 78 88 76 70 72C66 82 64 92 61 104Z',
  bun: 'M64 88C58 52 78 41 100 41C122 41 142 52 136 88C132 70 118 60 100 60C82 60 68 70 64 88Z',
};

/** Outline of the mouth, and of the lips around it. */
export function mouthPaths({ open, wide }: Mouth, smile: number) {
  const half = 11.5 + wide * (wide < 0 ? 4.5 : 2.6) + smile * 1.8 - open * 0.8;
  const corner = 119 - smile * 2.2;
  const middle = 119 + smile * 5;
  const top = middle - open * 5;
  const bottom = middle + 0.4 + open * 19;
  const shape = (extra: number, up: number, down: number) =>
    `M${100 - half - extra} ${corner}Q100 ${top - up} ${100 + half + extra} ${corner}Q100 ${bottom + down} ${100 - half - extra} ${corner}Z`;
  // Rounded vowels push the lips forward, so they look fuller.
  const full = 1 - wide * 0.25;
  return { inner: shape(0, 0, 0), lips: shape(1.6, 4 * full, 6.6 * full) };
}

type Props = {
  voice: string;
  name: string;
  phase: Phase;
  /** The mouth right now, read from the sound being played. */
  mouth: () => Mouth;
  /** How loudly the user is talking, 0 to 1. */
  heard: () => number;
  className?: string;
};

function Eye({ x, look, id }: { x: number; look: Look; id: string }) {
  return (
    <g>
      <clipPath id={id}>
        <ellipse cx={x} cy='93' rx='6.6' ry='5.4' data-part='lid' />
      </clipPath>
      <g clipPath={`url(#${id})`}>
        <rect x={x - 8} y='86' width='16' height='14' fill='#fff' />
        <g data-part='gaze'>
          <circle cx={x} cy='93' r='4.1' fill='#3a2519' />
          <circle cx={x + 1.4} cy='91.4' r='1.2' fill='#fff' />
        </g>
      </g>
      <path data-part='lash' d={`M${x - 7} 93Q${x} 85.4 ${x + 7} 93`} fill='none' stroke='#2a1a14' strokeWidth='1.7' strokeLinecap='round' />
      <path
        data-part='brow'
        d={x < 100 ? 'M77 82Q85 76.5 93 80.5' : 'M107 80.5Q115 76.5 123 82'}
        fill='none'
        stroke={look.hairColour}
        strokeWidth='2.8'
        strokeLinecap='round'
      />
    </g>
  );
}

/** The person on the other end of the call. Their lips follow their voice. */
export function Face({ voice, name, phase, mouth, heard, className }: Props) {
  const look = lookFor(voice);
  const id = useId();
  const svg = useRef<SVGSVGElement>(null);
  const phaseRef = useRef(phase);
  phaseRef.current = phase;

  useEffect(() => {
    const parts = (name: string) => [...svg.current!.querySelectorAll<SVGElement>(`[data-part=${name}]`)];
    const [head] = parts('head');
    const [body] = parts('body');
    const [lips] = parts('lips');
    const inner = parts('inner');
    const [teeth] = parts('teeth');
    const lids = parts('lid');
    const lashes = parts('lash');
    const brows = parts('brow');
    const gazes = parts('gaze');
    const still = matchMedia('(prefers-reduced-motion: reduce)');

    const now = { open: 0, wide: 0, smile: 0.6, brow: 0, x: 0, y: 0, tilt: 0, nod: 0, lid: 1 };
    let last = performance.now();
    let blinkAt = last + 1500;
    let nodAt = 0;
    let glance = { x: 0, y: 0, until: 0 };
    let frame = 0;

    const draw = (time: number) => {
      frame = requestAnimationFrame(draw);
      if (time - last < 12) return; // 60 a second is plenty on a 120 Hz screen
      const passed = Math.min(0.1, (time - last) / 1000);
      last = time;
      const state = phaseRef.current;
      const talking = state === 'speaking';
      const calm = still.matches || state === 'paused';
      const ease = (key: keyof typeof now, target: number, seconds: number) => {
        now[key] += (target - now[key]) * (1 - Math.exp(-passed / seconds));
      };

      const sound = talking ? mouth() : CLOSED;
      ease('open', sound.open, sound.open > now.open ? 0.03 : 0.06);
      ease('wide', sound.open > 0.05 ? sound.wide : 0, 0.07);
      ease('smile', state === 'thinking' ? 0.15 : talking ? 0.45 : 0.7, 0.3);

      // Look at the user, with a short glance away now and then. Look up while thinking.
      if (time > glance.until) {
        const away = Math.random() < 0.3;
        glance = away
          ? { x: Math.random() * 3 - 1.5, y: Math.random() * 1.4 - 0.7, until: time + 300 + Math.random() * 500 }
          : { x: 0, y: 0, until: time + 1500 + Math.random() * 2500 };
      }
      ease('x', calm ? 0 : state === 'thinking' ? 2.1 : glance.x, 0.06);
      ease('y', calm ? 0 : state === 'thinking' ? -1.7 : glance.y, 0.06);
      ease('brow', state === 'thinking' ? 1.8 : talking ? now.open * 2 : 0, 0.12);

      // A small nod while the user talks, as a listener does.
      if (state === 'listening' && heard() > 0.25 && time > nodAt + 2600 + Math.random() * 2500) nodAt = time;
      const nodding = (time - nodAt) / 650;
      now.nod = nodAt && nodding < 1 && !calm ? Math.sin(nodding * Math.PI) * 2.6 : 0;

      if (time > blinkAt + 150) blinkAt = time + 1800 + Math.random() * 3800;
      const blink = time > blinkAt ? Math.abs((time - blinkAt) / 75 - 1) : 1;
      ease('lid', state === 'paused' ? 0.45 : 1, 0.2);
      const lid = Math.max(0.06, now.lid * (state === 'paused' ? 1 : blink));

      const sway = calm ? 0 : 1;
      const clock = time / 1000;
      ease('tilt', calm ? 0 : state === 'listening' ? 2.2 : state === 'thinking' ? -2.5 : 0, 0.5);
      const turn = now.tilt + sway * (Math.sin(clock * 0.9) * 0.7 + Math.sin(clock * 2.3) * (talking ? 1 : 0.2));
      const rise = now.nod + sway * (Math.sin(clock * 1.4) * 0.5 - (talking ? now.open * 1.1 : 0));
      head.setAttribute('transform', `translate(0 ${rise.toFixed(2)}) rotate(${turn.toFixed(2)} 100 146)`);
      body.setAttribute('transform', `translate(0 ${(sway * Math.sin(clock * 1.4) * 0.6).toFixed(2)})`);

      const shape = mouthPaths(now, now.smile);
      lips.setAttribute('d', shape.lips);
      for (const path of inner) path.setAttribute('d', shape.inner);
      teeth.setAttribute('opacity', Math.min(1, Math.max(0, now.open * 8 - 0.6)).toFixed(2));
      for (const part of lids) part.setAttribute('ry', (5.4 * lid).toFixed(2));
      for (const part of lashes) part.setAttribute('transform', `translate(0 ${(93 * (1 - lid)).toFixed(2)}) scale(1 ${lid.toFixed(3)})`);
      for (const part of gazes) part.setAttribute('transform', `translate(${now.x.toFixed(2)} ${now.y.toFixed(2)})`);
      for (const part of brows) part.setAttribute('transform', `translate(0 ${(-now.brow).toFixed(2)})`);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [mouth, heard, voice]);

  const rest = mouthPaths(CLOSED, 0.6);
  const back = HAIR_BACK[look.hair];
  return (
    <svg
      ref={svg}
      viewBox='0 0 200 200'
      role='img'
      aria-label={`${name}’s face`}
      className={cn('transition-opacity duration-500', (phase === 'connecting' || phase === 'paused') && 'opacity-50', className)}
    >
      <clipPath id={`${id}frame`}>
        <circle cx='100' cy='100' r='98' />
      </clipPath>
      <clipPath id={`${id}mouth`}>
        <path data-part='inner' d={rest.inner} />
      </clipPath>
      <g clipPath={`url(#${id}frame)`}>
        <rect width='200' height='200' fill={look.backdrop} />
        <g data-part='body'>
          {back && <path d={back} fill={look.hairColour} />}
          <path d='M30 204C32 172 58 162 86 156L114 156C142 162 168 172 170 204Z' fill={look.top} />
          <path d='M87 128L113 128L113 156Q100 172 87 156Z' fill={look.shade} />
        </g>
        <g data-part='head'>
          {look.hair === 'bun' && <circle cx='100' cy='36' r='15' fill={look.hairColour} />}
          <ellipse cx='65' cy='97' rx='6' ry='8.5' fill={look.shade} />
          <ellipse cx='135' cy='97' rx='6' ry='8.5' fill={look.shade} />
          <path d='M65 84C65 56 80 46 100 46C120 46 135 56 135 84C135 114 120 139 100 139C80 139 65 114 65 84Z' fill={look.skin} />
          {look.beard && (
            <path
              d='M65 92C66 118 80 142 100 142C120 142 134 118 135 92C131 104 126 109 117 109C110 105 90 105 83 109C74 109 69 104 65 92Z'
              fill={look.hairColour}
            />
          )}
          <path d='M99 94Q95.5 104 98 106Q100 107.5 103 106' fill='none' stroke={look.shade} strokeWidth='2.2' strokeLinecap='round' />
          <Eye x={85} look={look} id={`${id}left`} />
          <Eye x={115} look={look} id={`${id}right`} />
          <path data-part='lips' d={rest.lips} fill={look.lips} />
          <path data-part='inner' d={rest.inner} fill='#4a1a1c' stroke='#4a1a1c' strokeWidth='0.9' strokeLinejoin='round' />
          <g clipPath={`url(#${id}mouth)`}>
            <ellipse cx='100' cy='134' rx='8' ry='6' fill='#c8605f' />
            <rect data-part='teeth' opacity='0' x='88' y='110' width='24' height='9.8' rx='2' fill='#fff' />
          </g>
          <path d={HAIR_FRONT[look.hair]} fill={look.hairColour} />
          {look.glasses && (
            <g fill='none' stroke='#2b2b2e' strokeWidth='1.8'>
              <rect x='74.5' y='84.5' width='21' height='17' rx='7' />
              <rect x='104.5' y='84.5' width='21' height='17' rx='7' />
              <path d='M95.5 91Q100 88.5 104.5 91M74.5 91L66 89M125.5 91L134 89' />
            </g>
          )}
        </g>
      </g>
    </svg>
  );
}
