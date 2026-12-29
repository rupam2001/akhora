import { CLOSED, readMouth, type Mouth } from '@/lib/mouth';
import type { ServerEvent } from '@/lib/session';

const RATE = 16000;

type Handlers = {
  onEvent: (event: ServerEvent) => void;
  onSpeaking: (speaking: boolean) => void;
  onInterrupted: (itemId: string) => void;
  onClosed: (reason: string) => void;
};

type Clip = { itemId: string; source: AudioBufferSourceNode; start: number; duration: number };

function toBase64(buffer: ArrayBuffer) {
  return btoa(String.fromCharCode(...new Uint8Array(buffer)));
}

function toSamples(base64: string) {
  const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
  return Float32Array.from(new Int16Array(bytes.buffer), (sample) => sample / 32768);
}

/** One live conversation: microphone in, partner's voice out. */
export class VoiceClient {
  private context = new AudioContext({ sampleRate: RATE, latencyHint: 'interactive' });
  private output = this.context.createAnalyser();
  private input = this.context.createAnalyser();
  private stream?: MediaStream;
  private socket?: WebSocket;
  private clips: Clip[] = [];
  private playUntil = 0;
  private closed = false;
  private finishing = false;
  private speaking = true;
  private isMuted = false;

  constructor(private handlers: Handlers) {
    // Short enough to follow single sounds.
    this.output.fftSize = 512;
    this.output.smoothingTimeConstant = 0.3;
    this.output.connect(this.context.destination);
  }

  async start(url: string) {
    // The browser removes the partner's voice from the microphone, so laptop speakers work.
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    this.stream = stream;
    if (this.closed) return this.releaseMicrophone();
    await this.context.audioWorklet.addModule('/capture-worklet.js');
    if (this.closed) return this.releaseMicrophone();

    const socket = new WebSocket(url);
    this.socket = socket;
    socket.onmessage = (message) => this.receive(JSON.parse(message.data));
    socket.onclose = () => this.end('The voice engine disconnected.');
    await new Promise<void>((resolve, reject) => {
      socket.onopen = () => resolve();
      socket.onerror = () => reject(new Error('The voice engine isn’t ready.'));
    });

    const capture = new AudioWorkletNode(this.context, 'capture');
    capture.port.onmessage = ({ data }: MessageEvent<ArrayBuffer>) => {
      // Silence keeps the engine's sense of time while muted.
      this.send({ type: 'input_audio_buffer.append', audio: toBase64(this.muted ? new ArrayBuffer(data.byteLength) : data) });
    };
    this.context.createMediaStreamSource(stream).connect(this.input).connect(capture);
  }

  private send(event: object) {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(event));
  }

  get muted() {
    return this.isMuted;
  }

  set muted(muted: boolean) {
    this.isMuted = muted;
    this.reportPlayback();
  }

  setPace(pace: number) {
    this.send({ type: 'akhora.pace', pace });
  }

  private setSpeaking(speaking: boolean) {
    this.handlers.onSpeaking(speaking);
    if (speaking === this.speaking) return;
    this.speaking = speaking;
    this.reportPlayback();
  }

  /** Silence only counts as your pause while you could be talking. */
  private reportPlayback() {
    this.send({ type: 'akhora.playback', speaking: this.speaking || this.isMuted });
  }

  private receive(event: ServerEvent) {
    if (this.closed) return;
    if (this.finishing) {
      if (event.type.startsWith('akhora.')) this.handlers.onEvent(event);
      return;
    }
    if (event.type === 'response.output_audio.delta' && event.item_id && event.delta) this.play(event.item_id, event.delta);
    if (event.type === 'input_audio_buffer.speech_started') this.interrupt();
    this.handlers.onEvent(event);
  }

  private play(itemId: string, audio: string) {
    const samples = toSamples(audio);
    if (samples.length === 0) return;
    const buffer = this.context.createBuffer(1, samples.length, RATE);
    buffer.copyToChannel(samples, 0);
    const source = this.context.createBufferSource();
    source.buffer = buffer;
    source.connect(this.output);
    const start = Math.max(this.context.currentTime + 0.02, this.playUntil);
    source.start(start);
    this.playUntil = start + buffer.duration;
    const clip = { itemId, source, start, duration: buffer.duration };
    this.clips = [...this.clips.filter((old) => old.itemId === itemId || old.start + old.duration > start), clip];
    source.onended = () => {
      if (this.clips.at(-1) === clip) this.setSpeaking(false);
    };
    this.setSpeaking(true);
  }

  /** Stop at once, and tell the engine how much was heard so it remembers only that. */
  private interrupt() {
    const now = this.context.currentTime;
    if (now >= this.playUntil) return;
    const cut = new Set(this.clips.filter((clip) => clip.start + clip.duration > now).map((clip) => clip.itemId));
    for (const itemId of cut) {
      const heard = this.clips
        .filter((clip) => clip.itemId === itemId)
        .reduce((total, clip) => total + Math.min(clip.duration, Math.max(0, now - clip.start)), 0);
      this.send({ type: 'conversation.item.truncate', item_id: itemId, content_index: 0, audio_end_ms: Math.floor(heard * 1000) });
      this.send({ type: 'conversation.item.retrieve', item_id: itemId });
      this.handlers.onInterrupted(itemId);
    }
    this.silence();
  }

  private silence() {
    for (const clip of this.clips) {
      clip.source.onended = null;
      clip.source.stop();
    }
    this.clips = [];
    this.playUntil = 0;
    this.setSpeaking(false);
  }

  /** Freezes the microphone and playback together, so the conversation resumes mid-word. */
  setPaused(paused: boolean) {
    // Ending the session while this is pending rejects it, which is fine.
    (paused ? this.context.suspend() : this.context.resume()).catch(() => undefined);
  }

  /** Loudness right now, from 0 to 1, and whose it is. */
  level() {
    const you = this.context.currentTime >= this.playUntil;
    if (you && this.muted) return { level: 0, you };
    const samples = new Float32Array(512);
    (you ? this.input : this.output).getFloatTimeDomainData(samples);
    const rms = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
    return { level: Math.min(1, Math.sqrt(rms) * 1.8), you };
  }

  /** The shape of the partner's mouth for the sound playing now. */
  mouth(): Mouth {
    if (this.closed || this.context.state !== 'running' || this.context.currentTime >= this.playUntil) return CLOSED;
    const samples = new Float32Array(this.output.fftSize);
    const decibels = new Float32Array(this.output.frequencyBinCount);
    this.output.getFloatTimeDomainData(samples);
    this.output.getFloatFrequencyData(decibels);
    return readMouth(samples, decibels, RATE / this.output.fftSize);
  }

  /** Stop talking and listening, but stay connected for the report. False if there is nothing to report on. */
  finish() {
    if (this.closed || this.socket?.readyState !== WebSocket.OPEN) {
      this.close();
      return false;
    }
    this.finishing = true;
    this.silence();
    this.send({ type: 'akhora.end' });
    this.releaseMicrophone();
    void this.context.close();
    return true;
  }

  private end(reason: string) {
    if (this.closed) return;
    this.close();
    this.handlers.onClosed(reason);
  }

  private releaseMicrophone() {
    this.stream?.getTracks().forEach((track) => track.stop());
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    this.socket?.close();
    if (this.finishing) return;
    this.silence();
    this.releaseMicrophone();
    void this.context.close();
  }
}
