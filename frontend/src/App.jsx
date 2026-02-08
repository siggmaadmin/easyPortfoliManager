import React, { useState, Suspense, lazy } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { Box, CircularProgress } from '@mui/material';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import ProtectedRoute from './components/ProtectedRoute';

// Lazy-load pages for code splitting
const Login = lazy(() => import('./pages/Login'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const StockDetail = lazy(() => import('./pages/StockDetail'));
const Frameworks = lazy(() => import('./pages/Frameworks'));
const Settings = lazy(() => import('./pages/Settings'));
const TaxCenter = lazy(() => import('./pages/TaxCenter'));
const DividendTracker = lazy(() => import('./pages/DividendTracker'));
const BenchmarkComparison = lazy(() => import('./pages/BenchmarkComparison'));
const Rebalancing = lazy(() => import('./pages/Rebalancing'));
const NetWorth = lazy(() => import('./pages/NetWorth'));
const ETFAnalytics = lazy(() => import('./pages/ETFAnalytics'));
const CryptoPage = lazy(() => import('./pages/CryptoPage'));
const Simulation = lazy(() => import('./pages/Simulation'));

function PageLoader() {
  return (
    <Box className="flex items-center justify-center h-full min-h-[400px]">
      <CircularProgress />
    </Box>
  );
}

function AuthenticatedLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <Box className="app-layout">
      <Sidebar open={mobileOpen} onClose={() => setMobileOpen(false)} />
      <Box className="main-content">
        <TopBar onMenuToggle={() => setMobileOpen((prev) => !prev)} />
        <Box className="page-container">
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/stocks" element={<StockDetail />} />
              <Route path="/stocks/:symbol" element={<StockDetail />} />
              <Route path="/frameworks" element={<Frameworks />} />
              <Route path="/tax" element={<TaxCenter />} />
              <Route path="/dividends" element={<DividendTracker />} />
              <Route path="/benchmarks" element={<BenchmarkComparison />} />
              <Route path="/rebalancing" element={<Rebalancing />} />
              <Route path="/net-worth" element={<NetWorth />} />
              <Route path="/etf" element={<ETFAnalytics />} />
              <Route path="/crypto" element={<CryptoPage />} />
              <Route path="/simulation" element={<Simulation />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </Box>
      </Box>
    </Box>
  );
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <AuthenticatedLayout />
            </ProtectedRoute>
          }
        />
      </Routes>
    </Suspense>
  );
}
