import { useCallback, useEffect, useRef, useState } from 'react';

/* Minimal typing for the (still vendor-prefixed) Web Speech API. */
interface Rec {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult:
    | ((e: {
        results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>;
      }) => void)
    | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
type RecCtor = new () => Rec;

function ctor(): RecCtor | null {
  const w = window as unknown as { SpeechRecognition?: RecCtor; webkitSpeechRecognition?: RecCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

const END_OF_SPEECH_MS = 1800; // wait this long after the last word before deciding the caller is done
const NO_SPEECH_MS = 10000;

export const speechRecognitionSupported = () => typeof window !== 'undefined' && ctor() !== null;

/** Browser speech-to-text (Chrome/Edge): fast, no server CPU. Same shape as useVoiceRecorder, but yields text. */
export function useSpeechRecognition({
  onText,
  lang,
}: {
  onText: (text: string) => void;
  lang: string;
}) {
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [interim, setInterim] = useState('');
  const recRef = useRef<Rec | null>(null);
  const onTextRef = useRef(onText);
  onTextRef.current = onText;

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback(
    (mode: 'hold' | 'auto') => {
      const C = ctor();
      if (!C || recRef.current) return;
      setError(null);
      const rec = new C();
      rec.lang = lang;
      rec.continuous = true; // we decide when the sentence is over, not the browser
      rec.interimResults = true; // interim results = "still talking" signal
      let text = '';
      let timer: number | undefined;
      const arm = (ms: number) => {
        window.clearTimeout(timer);
        if (mode === 'auto') timer = window.setTimeout(() => rec.stop(), ms);
      };
      arm(NO_SPEECH_MS);
      rec.onresult = (e) => {
        text = '';
        for (let i = 0; i < e.results.length; i++) text += ' ' + e.results[i][0].transcript;
        setInterim(text.trim());
        arm(END_OF_SPEECH_MS); // any new word (even interim) means the caller is still talking
      };
      rec.onerror = (e) => {
        if (e.error !== 'no-speech' && e.error !== 'aborted') {
          setError(
            e.error === 'not-allowed'
              ? 'Microphone blocked. Allow microphone access in the browser and try again.'
              : `Speech recognition error: ${e.error}`,
          );
        }
      };
      rec.onend = () => {
        window.clearTimeout(timer);
        setInterim('');
        recRef.current = null;
        setRecording(false);
        if (text.trim()) onTextRef.current(text.trim());
      };
      recRef.current = rec;
      rec.start();
      setRecording(true);
    },
    [lang],
  );

  useEffect(() => () => recRef.current?.stop(), []);
  return { recording, error, interim, start, stop };
}
