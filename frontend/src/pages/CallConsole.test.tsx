import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider } from '../components/Toast';
import CallConsole from './CallConsole';

let finish: (b: Blob) => void = () => undefined;
const start = vi.fn();
const stop = vi.fn();

vi.mock('../hooks/useVoiceRecorder', () => ({
  useVoiceRecorder: (o: { onFinished: (b: Blob) => void }) => {
    finish = o.onFinished;
    return { recording: false, analyser: null, error: null, start, stop };
  },
}));

const startSession = vi.fn();
const sendTurn = vi.fn();
const endSession = vi.fn();
vi.mock('../api/voice', () => ({
  startSession: (...a: unknown[]) => startSession(...a),
  sendTurn: (...a: unknown[]) => sendTurn(...a),
  endSession: (...a: unknown[]) => endSession(...a),
}));

const renderConsole = () =>
  render(
    <ToastProvider>
      <CallConsole />
    </ToastProvider>,
  );

describe('CallConsole', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    startSession.mockResolvedValue({
      sessionId: 's1',
      greeting: 'Namaste! Main kya madad kar sakti hoon?',
    });
  });

  it('is idle with a disabled mic until a call is started', () => {
    renderConsole();
    expect(screen.getByRole('button', { name: /hold to talk/i })).toBeDisabled();
    expect(screen.getByText('No conversation yet.')).toBeInTheDocument();
  });

  it('runs a full turn: transcript, tool timeline, latency chips, outcome banner', async () => {
    const user = userEvent.setup();
    sendTurn.mockResolvedValue({
      transcript: 'kal shaam 5 baje Dr Sharma ke saath appointment chahiye',
      replyText: 'Kal shaam 5 baje slot khaali hai. Kya main book kar dun?',
      replyAudioBase64: null,
      actions: [
        {
          tool: 'check_availability',
          arguments: { doctor: 'Sharma', date: '2026-12-19' },
          result: { ok: true, requested_slot_free: true },
          ok: true,
        },
      ],
      sessionOutcome: 'INFO_ONLY',
      timings: { sttMs: 410, llmMs: 900, ttsMs: 220, totalMs: 1600 },
    });
    renderConsole();

    await user.click(screen.getByRole('button', { name: /start new call/i }));
    expect(await screen.findByText(/Namaste! Main kya madad/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /hold to talk/i }));
    expect(start).toHaveBeenCalled();

    await act(async () => finish(new Blob(['x'], { type: 'audio/webm' })));

    expect(await screen.findByText(/kal shaam 5 baje Dr Sharma/)).toBeInTheDocument();
    expect(screen.getByText(/slot khaali hai/)).toBeInTheDocument();
    expect(screen.getByText('check_availability')).toBeInTheDocument();
    const chips = screen.getByTestId('latency-chips');
    expect(chips).toHaveTextContent('STT 410 ms');
    expect(chips).toHaveTextContent('LLM 900 ms');
    expect(chips).toHaveTextContent('TTS 220 ms');
    expect(screen.getByTestId('outcome-banner')).toHaveTextContent('INFO_ONLY');
    expect(sendTurn).toHaveBeenCalledWith('s1', expect.any(Blob));
  });

  it('ends the call and shows the final outcome', async () => {
    const user = userEvent.setup();
    endSession.mockResolvedValue({ id: 's1', outcome: 'BOOKED' });
    renderConsole();
    await user.click(screen.getByRole('button', { name: /start new call/i }));
    await user.click(await screen.findByRole('button', { name: /end call/i }));
    await waitFor(() =>
      expect(screen.getByTestId('outcome-banner')).toHaveTextContent(
        'Call ended · outcome: BOOKED',
      ),
    );
    expect(endSession).toHaveBeenCalledWith('s1');
    expect(screen.getByRole('button', { name: /start new call/i })).toBeInTheDocument();
  });

  it('shows an error toast when a turn fails', async () => {
    const user = userEvent.setup();
    sendTurn.mockRejectedValue(new Error('AI service unavailable'));
    renderConsole();
    await user.click(screen.getByRole('button', { name: /start new call/i }));
    await screen.findByText(/Namaste/);
    await act(async () => finish(new Blob(['x'])));
    expect(await screen.findByRole('alert')).toHaveTextContent('AI service unavailable');
  });
});

describe('quickReplies', () => {
  it('offers contextual one-tap answers', async () => {
    const { quickReplies } = await import('./CallConsole');
    expect(quickReplies()).toContain('Fees kitni hai?');
    expect(quickReplies('Aap kis doctor se milna chahenge?')).toEqual([
      'Dr. Anita Sharma',
      'Dr. Rohan Mehta',
    ]);
    expect(
      quickReplies(
        'Maaf kijiye, wo slot khaali nahi hai. Us din ke khaali slots: 10:30, 11:00, 10:30.',
      ),
    ).toEqual(['10:30', '11:00']);
    expect(quickReplies('Ek baar check kar leti hoon. Kya main ise book kar dun?')[0]).toMatch(
      /haan/i,
    );
  });
});
