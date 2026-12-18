import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { endSession, sendTurn, startSession, type TurnResponse } from '../api/voice';
import { useToast } from '../components/Toast';
import { Button, Card, Checkbox, Empty, Field, Input, Select } from '../components/ui';
import { speechRecognitionSupported, useSpeechRecognition } from '../hooks/useSpeechRecognition';
import { useVoiceRecorder } from '../hooks/useVoiceRecorder';

interface ChatMsg {
  role: 'user' | 'agent';
  text: string;
}
type Action = NonNullable<TurnResponse['actions']>[number];
type Phase = 'idle' | 'ready' | 'listening' | 'thinking' | 'speaking';

const OUTCOME_STYLE: Record<string, string> = {
  BOOKED: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  RESCHEDULED: 'bg-sky-50 text-sky-800 ring-sky-200',
  CANCELLED: 'bg-amber-50 text-amber-800 ring-amber-200',
  INFO_ONLY: 'bg-slate-100 text-slate-700 ring-slate-200',
  FAILED: 'bg-red-50 text-red-800 ring-red-200',
};

const START_CHIPS = [
  'Appointment book karni hai',
  'Clinic ke timings kya hain?',
  'Fees kitni hai?',
  'Clinic ka address batao',
];

/** Quick replies derived from what the assistant just asked, so the caller can tap instead of talk. */
export function quickReplies(last?: string): string[] {
  if (!last) return START_CHIPS;
  const t = last.toLowerCase();
  if (t.includes('kya main ise')) return ['Haan, confirm karo', 'Nahi, kuch badalna hai'];
  const times = last.match(/\b\d{2}:\d{2}\b/g);
  if (t.includes('khaali slots') && times) return [...new Set(times)].slice(0, 6);
  if (t.includes('kis doctor')) return ['Dr. Anita Sharma', 'Dr. Rohan Mehta'];
  if (t.includes('kis din') || t.includes('kis din aana'))
    return ['Aaj', 'Kal', 'Parso', 'Agle somvar'];
  if (t.includes('kis samay') || t.includes('kya samay'))
    return ['Subah 10 baje', 'Dopahar 2 baje', 'Shaam 5 baje'];
  if (t.includes('aur kuch madad') || t.includes('namaste')) return START_CHIPS;
  return [];
}

/** Prefer the browser's Indian voices (Edge "Natural" en-IN/hi-IN read Hinglish well); fall back to the server audio. */
function listVoices(): SpeechSynthesisVoice[] {
  if (typeof speechSynthesis === 'undefined') return [];
  return speechSynthesis.getVoices().filter((v) => /^(en|hi)[-_]IN/i.test(v.lang));
}
function bestVoice(name: string): SpeechSynthesisVoice | null {
  const voices = listVoices();
  const picked = voices.find((v) => v.name === name);
  if (picked) return picked;
  const score = (v: SpeechSynthesisVoice) =>
    (/natural|online/i.test(v.name) ? 4 : 0) +
    (/female|swara|neerja|heera|kalpana/i.test(v.name) ? 2 : 0) +
    (/^en/i.test(v.lang) ? 1 : 0);
  return [...voices].sort((a, b) => score(b) - score(a))[0] ?? null;
}

let currentAudio: HTMLAudioElement | null = null;

/** Silence the agent immediately (used when the caller starts talking: barge-in). */
function stopSpeaking() {
  if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel();
  currentAudio?.pause();
  currentAudio = null;
}

/** Speaks the reply; resolves when finished (or interrupted / unable to play). */
function playReply(
  text: string | null | undefined,
  base64: string | null | undefined,
  voiceName: string,
): Promise<void> {
  return new Promise((resolve) => {
    stopSpeaking();
    const voice = bestVoice(voiceName);
    if (voice && text) {
      const u = new SpeechSynthesisUtterance(text);
      u.voice = voice;
      u.lang = voice.lang;
      u.rate = 1;
      u.pitch = 1.05;
      u.onend = () => resolve();
      u.onerror = () => resolve();
      speechSynthesis.speak(u);
      return;
    }
    if (!base64 || typeof Audio === 'undefined') return resolve();
    try {
      const a = new Audio(`data:audio/wav;base64,${base64}`);
      currentAudio = a;
      a.onended = () => resolve();
      a.onerror = () => resolve();
      a.play().catch(() => resolve());
    } catch {
      resolve();
    }
  });
}

const PHASE_LABEL: Record<Phase, string> = {
  idle: 'Start a call to talk to Maya',
  ready: 'Tap the mic to talk, or type below',
  listening: 'Listening… take your time',
  thinking: 'Maya is thinking…',
  speaking: 'Maya is speaking · tap the mic to interrupt',
};

function Orb({
  phase,
  disabled,
  onPointerDown,
  onPointerUp,
  onKeyDown,
}: {
  phase: Phase;
  disabled: boolean;
  onPointerDown: () => void;
  onPointerUp: () => void;
  onKeyDown: (e: React.KeyboardEvent) => void;
}) {
  const listening = phase === 'listening';
  return (
    <div className="relative flex h-20 w-20 shrink-0 items-center justify-center">
      {(listening || phase === 'speaking') && (
        <>
          <span
            className={`absolute inset-0 rounded-full animate-ring ${listening ? 'bg-brand-400' : 'bg-orange-300'}`}
          />
          <span
            className={`absolute inset-0 rounded-full animate-ring [animation-delay:.8s] ${listening ? 'bg-brand-400' : 'bg-orange-300'}`}
          />
        </>
      )}
      <button
        type="button"
        disabled={disabled}
        aria-pressed={listening}
        aria-label={listening ? 'Stop recording' : 'Hold to talk, or tap to start and stop'}
        onPointerDown={onPointerDown}
        onPointerUp={onPointerUp}
        onKeyDown={onKeyDown}
        className={`relative z-10 flex h-16 w-16 items-center justify-center rounded-full text-white shadow-lg transition disabled:opacity-40 ${
          listening
            ? 'bg-brand-600'
            : 'bg-gradient-to-br from-brand-500 to-orange-400 hover:scale-105'
        }`}
      >
        {listening || phase === 'speaking' ? (
          <span className="flex h-6 items-center gap-1" aria-hidden="true">
            {[0, 0.15, 0.3, 0.45, 0.6].map((d) => (
              <span
                key={d}
                className="w-1 animate-bar rounded-full bg-white"
                style={{ animationDelay: `${d}s` }}
              />
            ))}
          </span>
        ) : (
          <svg viewBox="0 0 24 24" className="h-7 w-7" fill="currentColor" aria-hidden="true">
            <path d="M12 14a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v5a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z" />
          </svg>
        )}
      </button>
    </div>
  );
}

export default function CallConsole() {
  const toast = useToast();
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [actions, setActions] = useState<Action[]>([]);
  const [timings, setTimings] = useState<TurnResponse['timings'] | null>(null);
  const [outcome, setOutcome] = useState<string | null>(null);
  const [ended, setEnded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [draft, setDraft] = useState('');
  const [handsFree, setHandsFree] = useState(true);
  const [voiceName, setVoiceName] = useState('');
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const pressStart = useRef(0);
  const mode = useRef<'hold' | 'auto'>('auto');
  const sessionRef = useRef<string | null>(null);
  sessionRef.current = sessionId;
  const handsFreeRef = useRef(true);
  handsFreeRef.current = handsFree;
  const voiceRef = useRef('');
  voiceRef.current = voiceName;
  const endedRef = useRef(false);
  const listenRef = useRef<(m: 'hold' | 'auto') => void>(() => undefined);
  const chatEnd = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof speechSynthesis === 'undefined') return;
    const load = () => setVoices(listVoices());
    load();
    speechSynthesis.addEventListener?.('voiceschanged', load);
    return () => speechSynthesis.removeEventListener?.('voiceschanged', load);
  }, []);

  const say = useCallback(
    async (text: string | null | undefined, audio: string | null | undefined) => {
      setSpeaking(true);
      await playReply(text, audio, voiceRef.current);
      setSpeaking(false);
      // hands-free: once Maya has finished speaking, listen for the caller's answer
      if (handsFreeRef.current && !endedRef.current && sessionRef.current)
        listenRef.current('auto');
    },
    [],
  );

  const onFinished = useCallback(
    async (input: Blob | string) => {
      const id = sessionRef.current;
      if (!id) return;
      if (typeof input === 'string') setMessages((m) => [...m, { role: 'user', text: input }]);
      setBusy(true);
      try {
        const turn = await sendTurn(id, input);
        setMessages((m) => {
          const base =
            typeof input === 'string' || !turn.transcript
              ? m
              : [...m, { role: 'user' as const, text: turn.transcript }];
          return [...base, { role: 'agent' as const, text: turn.replyText ?? '' }];
        });
        setActions((a) => [...a, ...(turn.actions ?? [])]);
        setTimings(turn.timings ?? null);
        if (turn.sessionOutcome) setOutcome(turn.sessionOutcome);
        setBusy(false);
        void say(turn.replyText, turn.replyAudioBase64);
      } catch (e) {
        setBusy(false);
        toast.push('error', e instanceof Error ? e.message : 'Voice turn failed');
      }
    },
    [toast, say],
  );

  const server = useVoiceRecorder({ onFinished: (b) => void onFinished(b) });
  const [useBrowserStt, setUseBrowserStt] = useState(speechRecognitionSupported());
  const [lang, setLang] = useState('en-IN');
  const browser = useSpeechRecognition({ onText: (t) => void onFinished(t), lang });
  const rec = useBrowserStt
    ? { ...browser, analyser: null as AnalyserNode | null }
    : { ...server, interim: '' };
  const interim = rec.interim;

  const listen = (m: 'hold' | 'auto') => {
    stopSpeaking(); // barge-in: Maya goes quiet as soon as the caller starts to talk
    setSpeaking(false);
    void rec.start(m);
  };
  listenRef.current = listen;

  useEffect(
    () => chatEnd.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' }),
    [messages, busy, interim],
  );

  async function startCall() {
    try {
      const s = await startSession();
      endedRef.current = false;
      sessionRef.current = s.sessionId ?? null;
      setSessionId(s.sessionId ?? null);
      setMessages([{ role: 'agent', text: s.greeting ?? '' }]);
      setActions([]);
      setTimings(null);
      setOutcome(null);
      setEnded(false);
      void say(s.greeting, null);
    } catch (e) {
      toast.push('error', e instanceof Error ? e.message : 'Could not start call');
    }
  }

  async function endCall() {
    if (!sessionId) return;
    endedRef.current = true;
    stopSpeaking();
    setSpeaking(false);
    rec.stop();
    try {
      const s = await endSession(sessionId);
      setOutcome(s.outcome ?? null);
      setEnded(true);
    } catch (e) {
      toast.push('error', e instanceof Error ? e.message : 'Could not end call');
    }
  }

  function submitText(e?: FormEvent, text = draft) {
    e?.preventDefault();
    const t = text.trim();
    if (!t || !active || busy) return;
    stopSpeaking();
    setSpeaking(false);
    rec.stop();
    setDraft('');
    void onFinished(t);
  }

  const active = sessionId !== null && !ended;
  const micDisabled = !active || busy;
  const phase: Phase = !active
    ? 'idle'
    : rec.recording
      ? 'listening'
      : busy
        ? 'thinking'
        : speaking
          ? 'speaking'
          : 'ready';
  const lastAgent = [...messages].reverse().find((m) => m.role === 'agent')?.text;
  const chips = active && !busy ? quickReplies(lastAgent) : [];
  const status =
    active && phase === 'listening' && !rec.recording
      ? 'Tap the mic to talk, or type below'
      : PHASE_LABEL[phase];

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
      <Card className="flex min-h-[70vh] flex-col !p-0">
        <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-orange-400 font-bold text-white">
            M
          </div>
          <div className="min-w-0 flex-1">
            <div className="font-semibold leading-tight">Maya</div>
            <div className="truncate text-xs text-ink-400" aria-live="polite">
              {status}
            </div>
          </div>
          {!active ? (
            <Button onClick={() => void startCall()}>Start new call</Button>
          ) : (
            <Button variant="danger" onClick={() => void endCall()}>
              End call
            </Button>
          )}
        </div>

        {outcome && (
          <div
            role="status"
            data-testid="outcome-banner"
            className={`mx-5 mt-3 rounded-xl px-4 py-2 text-sm font-medium ring-1 ${OUTCOME_STYLE[outcome] ?? 'bg-slate-100 ring-slate-200'}`}
          >
            {ended ? 'Call ended' : 'Call in progress'} · outcome: {outcome}
          </div>
        )}

        <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4" style={{ maxHeight: '52vh' }}>
          {messages.length === 0 ? (
            <Empty>No conversation yet.</Empty>
          ) : (
            <ul className="space-y-3" aria-live="polite">
              {messages.map((m, i) => (
                <li
                  key={i}
                  className={`flex animate-rise ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <span
                    className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                      m.role === 'user'
                        ? 'rounded-br-md bg-gradient-to-br from-brand-500 to-orange-400 text-white'
                        : 'rounded-bl-md bg-slate-100 text-ink-900'
                    }`}
                  >
                    <span className="sr-only">{m.role === 'user' ? 'Caller: ' : 'Agent: '}</span>
                    {m.text}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {interim && (
            <div className="flex justify-end">
              <span className="max-w-[82%] rounded-2xl rounded-br-md border border-dashed border-brand-300 px-4 py-2.5 text-sm italic text-brand-700">
                {interim}…
              </span>
            </div>
          )}
          {busy && (
            <div className="flex" role="status" aria-label="Maya is typing">
              <span className="flex items-center gap-1 rounded-2xl rounded-bl-md bg-slate-100 px-4 py-3">
                {[0, 0.2, 0.4].map((d) => (
                  <span
                    key={d}
                    className="h-2 w-2 animate-dot rounded-full bg-ink-400"
                    style={{ animationDelay: `${d}s` }}
                  />
                ))}
              </span>
            </div>
          )}
          <div ref={chatEnd} />
        </div>

        {chips.length > 0 && (
          <div className="flex flex-wrap gap-2 px-5 pb-2" aria-label="Quick replies">
            {chips.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => submitText(undefined, c)}
                className="rounded-full border border-brand-200 bg-brand-50 px-3.5 py-1.5 text-sm font-medium text-brand-700 transition hover:bg-brand-100"
              >
                {c}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={submitText}
          className="flex items-center gap-3 border-t border-slate-100 px-5 py-3"
        >
          <Orb
            phase={phase}
            disabled={micDisabled}
            onPointerDown={() => {
              if (micDisabled || rec.recording) return;
              pressStart.current = Date.now();
              mode.current = 'hold';
              listen('hold');
            }}
            onPointerUp={() => {
              if (micDisabled || mode.current !== 'hold') return;
              if (Date.now() - pressStart.current > 400)
                rec.stop(); // long press = push-to-talk
              else {
                mode.current = 'auto'; // quick tap = hands-free, ends after a natural pause
                rec.stop();
                listen('auto');
              }
            }}
            onKeyDown={(e) => {
              if (e.key === ' ' || e.key === 'Enter') {
                e.preventDefault();
                if (rec.recording) rec.stop();
                else listen('auto');
              }
            }}
          />
          <Input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={!active}
            placeholder={active ? 'Type a message…' : 'Start a call first'}
            aria-label="Type a message"
            className="min-w-0 flex-1 rounded-full bg-slate-50 px-4 py-3"
          />
          <Button type="submit" disabled={!active || busy || !draft.trim()}>
            Send
          </Button>
        </form>
        {rec.error && (
          <p role="alert" className="px-5 pb-3 text-sm text-red-600">
            {rec.error}
          </p>
        )}
      </Card>

      <div className="space-y-4">
        <Card title="Voice settings">
          <Checkbox
            label="Hands-free (listen after Maya speaks)"
            checked={handsFree}
            onChange={(e) => setHandsFree(e.target.checked)}
            className="!mb-2"
          />
          {speechRecognitionSupported() && (
            <>
              <Checkbox
                label="Browser speech recognition (fast)"
                checked={useBrowserStt}
                onChange={(e) => setUseBrowserStt(e.target.checked)}
                className="!mb-2"
              />
              {useBrowserStt && (
                <Field label="I speak">
                  <Select value={lang} onChange={(e) => setLang(e.target.value)}>
                    <option value="en-IN">English / Hinglish (en-IN)</option>
                    <option value="hi-IN">Hindi (hi-IN, Devanagari)</option>
                  </Select>
                </Field>
              )}
            </>
          )}
          {voices.length > 0 && (
            <Field label="Maya's voice">
              <Select value={voiceName} onChange={(e) => setVoiceName(e.target.value)}>
                <option value="">Auto (best Indian voice)</option>
                {voices.map((v) => (
                  <option key={v.name} value={v.name}>
                    {v.name}
                  </option>
                ))}
              </Select>
            </Field>
          )}
        </Card>
        <Card title="Latency (last turn)">
          {timings ? (
            <div className="flex flex-wrap gap-2" data-testid="latency-chips">
              {(
                [
                  ['STT', timings.sttMs],
                  ['LLM', timings.llmMs],
                  ['TTS', timings.ttsMs],
                  ['Total', timings.totalMs],
                ] as const
              ).map(([k, v]) => (
                <span key={k} className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium">
                  {k} {v} ms
                </span>
              ))}
            </div>
          ) : (
            <p className="text-sm text-ink-400">Speak to see timings.</p>
          )}
        </Card>
        <Card title="Agent actions">
          {actions.length === 0 ? (
            <Empty>No tool calls yet.</Empty>
          ) : (
            <ol className="space-y-3" data-testid="actions">
              {actions.map((a, i) => (
                <li key={i} className="border-l-4 border-brand-300 pl-3 text-sm">
                  <div className="flex items-center gap-2">
                    <code className="font-semibold">{a.tool}</code>
                    <span className={a.ok ? 'text-emerald-700' : 'text-red-600'}>
                      {a.ok ? '✓ ok' : '✗ failed'}
                    </span>
                  </div>
                  <pre className="mt-1 overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs">
                    {JSON.stringify(a.arguments, null, 1)}
                  </pre>
                  <pre className="mt-1 overflow-x-auto rounded-lg bg-slate-50 p-2 text-xs">
                    {JSON.stringify(a.result, null, 1)}
                  </pre>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </div>
  );
}
