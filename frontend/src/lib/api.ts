import type { Report } from '@/lib/feedback';

export type LanguageModel = {
  role: string;
  label: string;
  size_gb: number;
  min_memory_gb: number;
  fits: boolean;
  slow: boolean;
  installed: boolean;
  /** Seconds to the first sentence on this computer, once measured. */
  seconds: number | null;
};

export type SystemStatus = {
  memory_gb: number;
  enough_memory: boolean;
  language: { choice: string; active: string | null; recommended: string; options: LanguageModel[] };
  models: { ready: boolean; downloading: boolean; error: string | null; done_gb: number; total_gb: number };
  voice: 'stopped' | 'starting' | 'ready' | 'failed';
  voice_step: 'hearing' | 'thinking' | 'speaking' | null;
};

export type SceneDraft = {
  title: string;
  partner: string;
  voice: string;
  summary: string;
  goal: string;
  scenario: string;
  persona: string;
  focus: string[];
};

/** The starters keep their persona and voice to themselves; the user's own scenes have everything. */
export type Scene = Omit<SceneDraft, 'persona' | 'voice'> & { id: string } & (
    | { custom: false }
    | { custom: true; persona: string; voice: string }
  );

export type SessionRow = {
  id: string;
  scene_id: string;
  title: string;
  partner: string;
  started_at: string;
  duration_s: number;
  overall: number | null;
  lessons: number;
};

export type SavedTurn = { speaker: 'user' | 'partner'; text: string; interrupted: boolean };
export type Lesson = { id: string; started_at: string; duration_s: number; turns: SavedTurn[] };
export type SavedSession = {
  id: string;
  scene_id: string;
  scene: Scene;
  started_at: string;
  duration_s: number;
  turns: SavedTurn[];
  report: Report | null;
  lessons: Lesson[];
};

async function request(path: string, init?: RequestInit) {
  const response = await fetch(path, init);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response;
}

export const getSystem = async (): Promise<SystemStatus> => (await request('/api/system')).json();
export const getScenes = async (): Promise<Scene[]> => (await request('/api/scenes')).json();
export const startDownload = () => request('/api/system/download', { method: 'POST' });
export const restartVoice = () => request('/api/system/voice/restart', { method: 'POST' });

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

/** A model's role, or 'auto'. */
export const chooseModel = (role: string) => request('/api/system/model', json('PUT', { role }));
export const downloadModel = (role: string) => request(`/api/system/models/${role}/download`, { method: 'POST' });

export const getVoices = async (): Promise<{ id: string; label: string }[]> => (await request('/api/voices')).json();
export const draftScene = async (wanted: string): Promise<SceneDraft> =>
  (await request('/api/scenes/draft', json('POST', { request: wanted }))).json();
export const saveScene = async (draft: SceneDraft, id?: string): Promise<Scene> =>
  (await request(id ? `/api/scenes/${id}` : '/api/scenes', json(id ? 'PUT' : 'POST', draft))).json();
export const deleteScene = (id: string) => request(`/api/scenes/${id}`, { method: 'DELETE' });

export const getSessions = async (): Promise<SessionRow[]> => (await request('/api/sessions')).json();
export const getSession = async (id: string): Promise<SavedSession> => (await request(`/api/sessions/${id}`)).json();
export const deleteSession = (id: string) => request(`/api/sessions/${id}`, { method: 'DELETE' });
export const makeReport = (id: string) => request(`/api/sessions/${id}/report`, { method: 'POST' });

export const liveUrl = (sceneId: string) => `ws://${location.host}/api/scenes/${sceneId}/live`;
export const learnUrl = (sessionId: string) => `ws://${location.host}/api/sessions/${sessionId}/learn`;
