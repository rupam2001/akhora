import { useEffect, useRef } from 'react';

const BAR = 3;
const GAP = 3;

type Props = { active: boolean; level: () => { level: number; you: boolean } };

/** Scrolling record of who has been talking: you in green, your partner in grey. */
export function TurnRibbon({ active, level }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const bars = useRef<{ level: number; you: boolean }[]>([]);

  useEffect(() => {
    const canvas = canvasRef.current!;
    const context = canvas.getContext('2d')!;

    const draw = () => {
      const { clientWidth: width, clientHeight: height } = canvas;
      canvas.width = width * devicePixelRatio;
      canvas.height = height * devicePixelRatio;
      context.scale(devicePixelRatio, devicePixelRatio);
      const style = getComputedStyle(canvas);
      const visible = bars.current.slice(-Math.floor(width / (BAR + GAP)));
      visible.forEach((bar, index) => {
        const size = Math.max(2, bar.level * height);
        const colour = bar.level < 0.12 ? '--stroke-sub-300' : bar.you ? '--primary-base' : '--text-soft-400';
        context.fillStyle = style.getPropertyValue(colour);
        context.beginPath();
        context.roundRect(width - (visible.length - index) * (BAR + GAP), (height - size) / 2, BAR, size, BAR / 2);
        context.fill();
      });
    };

    draw();
    // With reduced motion, update in calm steps instead of a constant scroll.
    const pace = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1000 : 80;
    const timer = active
      ? setInterval(() => {
          bars.current = [...bars.current.slice(-600), level()];
          draw();
        }, pace)
      : undefined;
    const resize = new ResizeObserver(draw);
    resize.observe(canvas);
    const theme = new MutationObserver(draw);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return () => {
      clearInterval(timer);
      resize.disconnect();
      theme.disconnect();
    };
  }, [active, level]);

  return <canvas ref={canvasRef} aria-hidden className='h-8 w-full' />;
}
