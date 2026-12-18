import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';

type Kind = 'error' | 'success' | 'info';
interface ToastItem {
  id: number;
  kind: Kind;
  message: string;
}
interface ToastApi {
  push: (kind: Kind, message: string) => void;
}

const Ctx = createContext<ToastApi>({ push: () => undefined });
export const useToast = () => useContext(Ctx);

let nextId = 1;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((kind: Kind, message: string) => {
    const id = nextId++;
    setItems((cur) => [...cur, { id, kind, message }]);
    setTimeout(() => setItems((cur) => cur.filter((t) => t.id !== id)), 6000);
  }, []);
  const api = useMemo(() => ({ push }), [push]);
  const color: Record<Kind, string> = {
    error: 'bg-red-600',
    success: 'bg-emerald-600',
    info: 'bg-slate-700',
  };
  return (
    <Ctx.Provider value={api}>
      {children}
      <div
        className="fixed bottom-4 right-4 z-50 flex max-w-sm flex-col gap-2"
        role="region"
        aria-label="Notifications"
      >
        {items.map((t) => (
          <div
            key={t.id}
            role={t.kind === 'error' ? 'alert' : 'status'}
            className={`${color[t.kind]} rounded px-4 py-3 text-sm text-white shadow-lg`}
          >
            {t.message}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
