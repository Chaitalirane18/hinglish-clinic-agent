import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from './auth';
import { BrandMark, Button } from './components/ui';
import { useLiveEvents } from './hooks/useLiveEvents';

const links = [
  { to: '/', label: 'Call Console', end: true },
  { to: '/calendar', label: 'Calendar' },
  { to: '/history', label: 'Call History' },
  { to: '/analytics', label: 'Analytics' },
  { to: '/reports', label: 'Reports' },
  { to: '/admin', label: 'Admin', admin: true },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  useLiveEvents(!!user);

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white/90 backdrop-blur sticky top-0 z-20">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3">
          <span className="flex items-center gap-2 text-lg font-extrabold tracking-tight">
            <BrandMark />
            <span className="bg-gradient-to-r from-brand-600 to-orange-500 bg-clip-text text-transparent">
              Maya
            </span>
            <span className="hidden text-xs font-medium text-ink-400 sm:inline">
              clinic assistant
            </span>
          </span>
          <button
            type="button"
            className="ml-auto rounded p-2 ring-1 ring-slate-300 md:hidden"
            aria-label="Toggle navigation"
            aria-expanded={open}
            onClick={() => setOpen((o) => !o)}
          >
            ☰
          </button>
          <nav
            aria-label="Main"
            className={`${open ? 'flex' : 'hidden'} absolute left-0 right-0 top-14 z-10 flex-col gap-1 border-b bg-white p-3 md:static md:flex md:flex-row md:border-0 md:p-0`}
          >
            {links
              .filter((l) => !l.admin || user?.role === 'ADMIN')
              .map((l) => (
                <NavLink
                  key={l.to}
                  to={l.to}
                  end={l.end}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `rounded-full px-4 py-2 text-sm ${isActive ? 'bg-brand-50 font-semibold text-brand-700' : 'text-slate-600 hover:bg-slate-100'}`
                  }
                >
                  {l.label}
                </NavLink>
              ))}
          </nav>
          <div className="hidden items-center gap-3 md:flex md:ml-auto">
            <span className="flex items-center gap-2 rounded-full bg-slate-100 py-1 pl-1 pr-3 text-sm text-ink-900">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-700">
                {user?.fullName?.[0]?.toUpperCase()}
              </span>
              {user?.fullName}
            </span>
            <Button variant="secondary" onClick={logout}>
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl p-4">
        <Outlet />
      </main>
    </div>
  );
}
