import { useCallback, useEffect, useRef, useState } from 'react';
import { savedPace, savePace } from '@/lib/pace';
import { CLOSED } from '@/lib/mouth';
import type { LessonPoint, Score, Wrapup } from '@/lib/feedback';
import { markInterrupted, updateTurns, type Phase, type Turn } from '@/lib/session';
import { VoiceClient } from '@/lib/voice-client';

function explain(error: unknown) {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotAllowedError')
    return 'Akhora can’t hear you. Allow the microphone in System Settings, under Privacy & Security, then try again.';
  if (name === 'NotFoundError') return 'No microphone found. Connect one, then try again.';
  return error instanceof Error ? error.message : 'The session couldn’t start.';
}

/** onSaved is called once everything about the ended conversation is stored. */
export function useLiveSession(url: string, onSaved: (sessionId: string | null) => void) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [activity, setActivity] = useState<'connecting' | 'listening' | 'speaking' | 'thinking'>('connecting');
  const [paused, setPaused] = useState(false);
  const [ended, setEnded] = useState(false);
  const [muted, setMuted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [score, setScore] = useState<Score | null>(null);
  const [wrapup, setWrapup] = useState<Wrapup>({ status: 'none' });
  const [lesson, setLesson] = useState<{ points: LessonPoint[]; at: number }>({ points: [], at: 0 });
  const saved = useRef(onSaved);
  saved.current = onSaved;
  const finishing = useRef(false);
  const [pace, setPace] = useState(savedPace);
  const client = useRef<VoiceClient | null>(null);

  useEffect(() => {
    let current = true;
    const voice = new VoiceClient({
      onEvent: (event) => {
        if (event.type === 'akhora.score') return setScore(event as unknown as Score);
        if (event.type === 'akhora.report_progress')
          return setWrapup({ status: 'working', percent: event.percent ?? 0, step: event.step ?? '' });
        if (event.type === 'akhora.report_done') {
          finishing.current = false;
          voice.close();
          if (!event.session_id) return setWrapup({ status: 'too_short' });
          return saved.current(event.session_id);
        }
        if (event.type === 'akhora.lesson_plan') return setLesson({ points: event.points ?? [], at: 0 });
        if (event.type === 'akhora.lesson_point') return setLesson((value) => ({ ...value, at: event.index ?? value.at }));
        if (event.type === 'akhora.lesson_done') {
          voice.close();
          return saved.current(null);
        }
        setTurns((value) => updateTurns(value, event));
        if (event.type === 'input_audio_buffer.speech_started') setActivity('listening');
        if (event.type === 'input_audio_buffer.speech_stopped') setActivity('thinking');
        if (event.type === 'conversation.item.input_audio_transcription.completed' && !event.transcript?.trim())
          setActivity('listening');
      },
      onSpeaking: (speaking) => setActivity(speaking ? 'speaking' : 'listening'),
      onInterrupted: (id) => setTurns((value) => markInterrupted(value, id)),
      onClosed: (reason) => {
        if (finishing.current) {
          setWrapup({ status: 'failed' });
          return;
        }
        setError(reason);
        setEnded(true);
      },
    });
    client.current = voice;
    voice.start(`${url}?pace=${savedPace()}`).catch((problem) => {
      voice.close();
      if (!current) return;
      setError(explain(problem));
      setEnded(true);
    });
    return () => {
      current = false;
      voice.close();
    };
  }, [url]);

  const phase: Phase = ended ? 'ended' : paused ? 'paused' : activity;

  useEffect(() => {
    if (phase === 'paused' || phase === 'ended' || phase === 'connecting') return;
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, [phase === 'paused' || phase === 'ended' || phase === 'connecting']);

  const changePace = useCallback((value: number) => {
    setPace(value);
    savePace(value);
    client.current?.setPace(value);
  }, []);

  const toggleMute = useCallback(() => {
    if (!client.current) return;
    client.current.muted = !client.current.muted;
    setMuted(client.current.muted);
  }, []);

  const togglePause = useCallback(() => {
    setPaused((value) => {
      client.current?.setPaused(!value);
      return !value;
    });
  }, []);

  const end = useCallback(() => {
    finishing.current = true;
    const reporting = client.current?.finish();
    setWrapup(reporting ? { status: 'working', percent: 0, step: 'Saving the conversation' } : { status: 'too_short' });
    setEnded(true);
  }, []);

  const level = useCallback(() => client.current?.level() ?? { level: 0, you: true }, []);
  const mouth = useCallback(() => client.current?.mouth() ?? CLOSED, []);
  const heard = useCallback(() => {
    const now = level();
    return now.you ? now.level : 0;
  }, [level]);

  return { turns, phase, muted, error, seconds, score, wrapup, lesson, pace, changePace, toggleMute, togglePause, end, level, mouth, heard };
}
