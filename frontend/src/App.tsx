import { lazy, Suspense } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';

import { ThemeProvider } from './context/ThemeContext';
import { AppLayout } from './components/layout/AppLayout';
import { ErrorBoundary } from './components/layout/ErrorBoundary';
import { Loading } from './components/ui/Loading';

const OverviewPage = lazy(() => import('./pages/OverviewPage'));
const FleetPage = lazy(() => import('./pages/FleetPage'));
const PredictionsPage = lazy(() => import('./pages/PredictionsPage'));
const MaintenancePage = lazy(() => import('./pages/MaintenancePage'));
const CostsPage = lazy(() => import('./pages/CostsPage'));
const VendorsPage = lazy(() => import('./pages/VendorsPage'));
const ProcurementPage = lazy(() => import('./pages/ProcurementPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const SimulatorPage = lazy(() => import('./pages/SimulatorPage'));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

const titles: Record<string, string> = {
  '/': 'Overview',
  '/fleet': 'Fleet',
  '/predictions': 'Predictions',
  '/maintenance': 'Maintenance',
  '/costs': 'Costs',
  '/vendors': 'Vendors',
  '/procurement': 'Procurement',
  '/notifications': 'Notifications',
  '/simulator': 'Simulator',
};

function RouteFallback() {
  return (
    <div className="flex items-center justify-center py-12">
      <Loading label="Loading page…" />
    </div>
  );
}

function RoutedApp() {
  const location = useLocation();
  const title = titles[location.pathname] ?? 'SmartFleet';
  return (
    <AppLayout title={title}>
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/fleet" element={<FleetPage />} />
          <Route path="/predictions" element={<PredictionsPage />} />
          <Route path="/maintenance" element={<MaintenancePage />} />
          <Route path="/costs" element={<CostsPage />} />
          <Route path="/vendors" element={<VendorsPage />} />
          <Route path="/procurement" element={<ProcurementPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/simulator" element={<SimulatorPage />} />
        </Routes>
      </Suspense>
    </AppLayout>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <RoutedApp />
          </BrowserRouter>
        </QueryClientProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}