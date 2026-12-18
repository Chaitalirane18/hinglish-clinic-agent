import { useCallback, useEffect, useRef, useState } from 'react';

export type RecordMode = 'hold' | 'auto';

interface Options {
  /** Called with the recorded audio once recording stops (not called if nothing was said in auto mode). */
  onFinished: (blob: Blob) => void;
  silenceMs?: number;
  maxMs?: number;
}

const SPEECH_RMS = 0.03;

/** MediaRecorder wrapper: push-to-talk ('hold') or tap-to-start with auto-stop on silence ('auto'). */
export function useVoiceRecorder({ onFinished, silenceMs = 1800, maxMs = 30000 }: Options) {
  const [recording, setRecording] = useState(false);
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const cleanupRef = useRef<() => void>(() => undefined);
  const onFinishedRef = useRef(onFinished);
  onFinishedRef.current = onFinished;

  const stop = useCallback(() => {
    const r = recorderRef.current;
    if (r && r.state !== 'inactive') r.stop();
  }, []);

  const start = useCallback(
    async (mode: RecordMode) => {
      if (recorderRef.current && recorderRef.current.state !== 'inactive') return;
      setError(null);
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true },
        });
        const ctx = new AudioContext();
        const node = ctx.createAnalyser();
        node.fftSize = 1024;
        ctx.createMediaStreamSource(stream).connect(node);
        setAnalyser(node);

        const recorder = new MediaRecorder(stream);
        const chunks: Blob[] = [];
        let heardSpeech = false;
        let lastVoice = Date.now();
        const startedAt = Date.now();
        const buf = new Uint8Array(node.fftSize);

        const timer = window.setInterval(() => {
          node.getByteTimeDomainData(buf);
          let sum = 0;
          for (const v of buf) sum += ((v - 128) / 128) ** 2;
          const rms = Math.sqrt(sum / buf.length);
          const now = Date.now();
          if (rms > SPEECH_RMS) {
            heardSpeech = true;
            lastVoice = now;
          }
          if (mode === 'auto' && heardSpeech && now - lastVoice > silenceMs) stop();
          else if (mode === 'auto' && !heardSpeech && now - startedAt > 8000) {
            heardSpeech = false;
            stop();
          } else if (now - startedAt > maxMs) stop();
        }, 100);

        cleanupRef.current = () => {
          window.clearInterval(timer);
          stream.getTracks().forEach((t) => t.stop());
          void ctx.close();
          setAnalyser(null);
          setRecording(false);
        };
        recorder.ondataavailable = (e) => e.data.size > 0 && chunks.push(e.data);
        recorder.onstop = () => {
          cleanupRef.current();
          const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
          if (blob.size > 0 && (mode === 'hold' || heardSpeech)) onFinishedRef.current(blob);
        };
        recorderRef.current = recorder;
        recorder.start();
        setRecording(true);
      } catch {
        setError('Microphone unavailable. Allow microphone access in your browser and try again.');
      }
    },
    [stop, silenceMs, maxMs],
  );

  useEffect(
    () => () => {
      const r = recorderRef.current;
      if (r && r.state !== 'inactive') {
        r.onstop = null;
        r.stop();
      }
      cleanupRef.current();
    },
    [],
  );

  return { recording, analyser, error, start, stop };
}
