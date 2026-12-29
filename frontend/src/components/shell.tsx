import type { ReactNode } from 'react';
import { RiHistoryLine, RiMic2Line, RiSettings3Line, type RemixiconComponentType } from '@remixicon/react';
import { ThemeToggle } from '@/components/theme-toggle';
import { cn } from '@/utils/cn';

export type Tab = 'scenes' | 'history' | 'settings';

const TABS: { tab: Tab; label: string; icon: RemixiconComponentType }[] = [
  { tab: 'scenes', label: 'Scenes', icon: RiMic2Line },
  { tab: 'history', label: 'History', icon: RiHistoryLine },
  { tab: 'settings', label: 'Settings', icon: RiSettings3Line },
];

/** Side navigation around every page except a live conversation. */
export function Shell({ tab, onTab, children }: { tab: Tab; onTab: (tab: Tab) => void; children: ReactNode }) {
  return (
    <div className='flex h-full flex-col bg-bg-white-0 md:flex-row'>
      <aside className='flex shrink-0 items-center gap-4 border-b border-stroke-soft-200 bg-bg-weak-50 px-4 py-3 md:w-56 md:flex-col md:items-stretch md:border-b-0 md:border-r md:py-6'>
        <span className='px-3 text-label-md'>Akhora</span>
        <nav aria-label='Main' className='flex flex-1 gap-1 md:mt-4 md:flex-col'>
          {TABS.map(({ tab: name, label, icon: Icon }) => (
            <button
              key={name}
              type='button'
              aria-current={tab === name ? 'page' : undefined}
              onClick={() => onTab(name)}
              className={cn(
                'flex items-center gap-2.5 rounded-lg px-3 py-2 text-label-sm outline-none transition-colors',
                'focus-visible:ring-2 focus-visible:ring-primary-base',
                tab === name ? 'bg-bg-soft-200 text-text-strong-950' : 'text-text-sub-600 hover:bg-bg-soft-200/50',
              )}
            >
              <Icon className='size-5' aria-hidden />
              {label}
            </button>
          ))}
        </nav>
        <div className='px-2'>
          <ThemeToggle />
        </div>
      </aside>
      <main className='min-h-0 min-w-0 flex-1 overflow-y-auto'>{children}</main>
    </div>
  );
}
