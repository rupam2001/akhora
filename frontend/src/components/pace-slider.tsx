import { useEffect, useState } from 'react';
import * as Slider from '@/components/ui/slider';
import { FASTEST, SLOWEST } from '@/lib/pace';

type Props = { partner: string; pace: number; onChange: (pace: number) => void };

const describe = (pace: number) => (pace === 1 ? 'Normal' : `${pace.toFixed(1)}×`);

/** Changes how fast the AI speaks, from its next sentence. */
export function PaceSlider({ partner, pace, onChange }: Props) {
  const [shown, setShown] = useState(pace);
  useEffect(() => setShown(pace), [pace]);
  return (
    <div className='flex items-center gap-3 text-paragraph-sm text-text-sub-600'>
      <span aria-hidden className='hidden md:inline'>
        {partner}’s pace
      </span>
      <Slider.Root
        className='w-24 sm:w-32'
        min={SLOWEST}
        max={FASTEST}
        step={0.1}
        value={[shown]}
        onValueChange={([value]) => setShown(Math.round(value * 10) / 10)}
        onValueCommit={([value]) => onChange(Math.round(value * 10) / 10)}
      >
        <Slider.Thumb aria-label={`${partner}’s speaking pace`} aria-valuetext={describe(shown)} />
      </Slider.Root>
      <span aria-hidden className='w-12 tabular-nums'>
        {describe(shown)}
      </span>
    </div>
  );
}
