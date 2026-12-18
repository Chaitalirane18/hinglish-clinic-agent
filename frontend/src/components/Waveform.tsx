import { useEffect, useRef } from 'react';

export function Waveform({ analyser }: { analyser: AnalyserNode | null }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const g = canvas?.getContext('2d');
    if (!canvas || !g) return;
    let raf = 0;
    const data = new Uint8Array(analyser?.fftSize ?? 1024);
    const draw = () => {
      g.clearRect(0, 0, canvas.width, canvas.height);
      g.lineWidth = 2;
      g.strokeStyle = analyser ? '#ff3f6c' : '#cbd5e1';
      g.beginPath();
      if (analyser) analyser.getByteTimeDomainData(data);
      const n = data.length;
      for (let i = 0; i < n; i++) {
        const v = analyser ? data[i] / 128 : 1;
        const x = (i / (n - 1)) * canvas.width;
        const y = (v * canvas.height) / 2;
        if (i === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.stroke();
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [analyser]);
  return (
    <canvas
      ref={ref}
      width={600}
      height={64}
      className="h-16 w-full rounded bg-slate-100"
      role="img"
      aria-label={analyser ? 'Live microphone waveform' : 'Microphone idle'}
    />
  );
}
