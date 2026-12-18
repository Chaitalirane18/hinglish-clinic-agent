import { QueryCache, MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { AuthProvider, RequireAdmin, RequireAuth } from './auth';
import { useToast } from './components/Toast';
import Layout from './Layout';
import Admin from './pages/Admin';
import Analytics from './pages/Analytics';
import CallConsole from './pages/CallConsole';
import CallHistory, { CallDetail } from './pages/CallHistory';
import Calendar from './pages/Calendar';
import Login from './pages/Login';
import Reports from './pages/Reports';

export default function App() {
  const toast = useToast();
  const [client] = useState(() => {
    const onError = (e: unknown) =>
      toast.push('error', e instanceof Error ? e.message : 'Something went wrong');
    return new QueryClient({
      queryCache: new QueryCache({ onError }),
      mutationCache: new MutationCache({ onError }),
      defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
    });
  });
  return (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            element={
              <RequireAuth>
                <Layout />
              </RequireAuth>
            }
          >
            <Route index element={<CallConsole />} />
            <Route path="calendar" element={<Calendar />} />
            <Route path="history" element={<CallHistory />} />
            <Route path="history/:id" element={<CallDetail />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="reports" element={<Reports />} />
            <Route
              path="admin"
              element={
                <RequireAdmin>
                  <Admin />
                </RequireAdmin>
              }
            />
          </Route>
        </Routes>
      </AuthProvider>
    </QueryClientProvider>
  );
}
