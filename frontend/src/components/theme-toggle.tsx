import { useEffect, useState } from 'react';
import { RiMoonLine, RiSunLine } from '@remixicon/react';
import * as CompactButton from '@/components/ui/compact-button';

const saved = () => localStorage.getItem('theme') ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');

export const applyTheme = (theme = saved()) => document.documentElement.classList.toggle('dark', theme === 'dark');

export function ThemeToggle() {
  const [theme, setTheme] = useState(saved);
  useEffect(() => void applyTheme(theme), [theme]);
  const next = theme === 'dark' ? 'light' : 'dark';
  return (
    <CompactButton.Root
      variant='ghost'
      aria-label={`Use ${next} theme`}
      onClick={() => {
        localStorage.setItem('theme', next);
        setTheme(next);
      }}
    >
      <CompactButton.Icon as={theme === 'dark' ? RiSunLine : RiMoonLine} />
    </CompactButton.Root>
  );
}
