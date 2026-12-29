import { useCallback, useEffect, useState } from 'react';
import { Shell, type Tab } from '@/components/shell';
import {
  getScenes,
  getSessions,
  getSystem,
  type SavedSession,
  type Scene,
  type SessionRow,
  type SystemStatus,
} from '@/lib/api';
import { betterModel } from '@/lib/models';
import { History } from '@/routes/history';
import { Home } from '@/routes/home';
import { LearnSession } from '@/routes/learn-session';
import { LiveSession } from '@/routes/live-session';
import { SceneForm } from '@/routes/scene-form';
import { SessionPage } from '@/routes/session-page';
import { Settings } from '@/routes/settings';
import { Setup } from '@/routes/setup';

type View =
  | { name: 'tab' }
  | { name: 'scene'; scene: Scene | null }
  | { name: 'session'; id: string }
  | { name: 'live'; scene: Scene; take: number }
  | { name: 'learn'; session: SavedSession; take: number };

export function App() {
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [tab, setTab] = useState<Tab>('scenes');
  const [view, setView] = useState<View>({ name: 'tab' });
  const talking = view.name === 'live' || view.name === 'learn';

  const refresh = useCallback(() => {
    getSystem().then(setSystem, () => undefined);
  }, []);

  // Keep watching except during a conversation, so a stopped voice engine shows up.
  useEffect(() => {
    if (talking) return;
    refresh();
    const timer = setInterval(refresh, 1000);
    return () => clearInterval(timer);
  }, [talking, refresh]);

  useEffect(() => {
    if (view.name !== 'tab') return;
    getScenes().then(setScenes, () => undefined);
    getSessions().then(setSessions, () => undefined);
  }, [view.name]);

  const home = () => setView({ name: 'tab' });
  const start = (scene: Scene) => setView({ name: 'live', scene, take: Date.now() });

  if (view.name === 'live')
    return (
      <LiveSession
        key={view.take}
        scene={view.scene}
        onSaved={(id) => (id ? setView({ name: 'session', id }) : home())}
        onAgain={() => start(view.scene)}
        onLeave={home}
      />
    );
  if (view.name === 'learn') {
    const back = () => setView({ name: 'session', id: view.session.id });
    return (
      <LearnSession
        key={view.take}
        session={view.session}
        onSaved={back}
        onAgain={() => setView({ ...view, take: Date.now() })}
        onLeave={back}
      />
    );
  }

  if (!system) return null;
  if (system.voice !== 'ready') return <Setup system={system} onChange={refresh} />;

  const open = (id: string) => setView({ name: 'session', id });
  return (
    <Shell
      tab={tab}
      onTab={(next) => {
        setTab(next);
        home();
      }}
    >
      {view.name === 'scene' ? (
        <SceneForm key={view.scene?.id ?? 'new'} scene={view.scene} onSaved={home} onBack={home} />
      ) : view.name === 'session' ? (
        <SessionPage
          key={view.id}
          id={view.id}
          sceneIds={scenes.map((scene) => scene.id)}
          onAgain={(sceneId) => start(scenes.find((scene) => scene.id === sceneId)!)}
          onLearn={(session) => setView({ name: 'learn', session, take: Date.now() })}
          onBack={home}
          onDeleted={home}
        />
      ) : tab === 'history' ? (
        <History sessions={sessions} onOpen={open} />
      ) : tab === 'settings' ? (
        <Settings system={system} onChange={refresh} />
      ) : (
        <Home
          better={betterModel(system)}
          onSettings={() => setTab('settings')}
          scenes={scenes}
          sessions={sessions}
          onStart={start}
          onCreate={() => setView({ name: 'scene', scene: null })}
          onEdit={(scene) => setView({ name: 'scene', scene })}
          onOpen={open}
          onHistory={() => setTab('history')}
        />
      )}
    </Shell>
  );
}
