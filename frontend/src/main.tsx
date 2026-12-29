import '@fontsource-variable/atkinson-hyperlegible-next';
import '@fontsource-variable/inter';
import './theme.css';

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from '@/app';
import { applyTheme } from '@/components/theme-toggle';

applyTheme();
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
