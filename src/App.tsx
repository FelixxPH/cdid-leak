import { AnimatePresence, LazyMotion, MotionConfig, domAnimation } from 'framer-motion';
import { Suspense, lazy, useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Footer } from './components/Footer';
import { Header } from './components/Header';
import { useTheme } from './hooks/useTheme';
import { CarDetailPage } from './pages/CarDetailPage';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';

const BoxesPage = lazy(() => import('./pages/BoxesPage').then((m) => ({ default: m.BoxesPage })));
const ComparePage = lazy(() =>
  import('./pages/ComparePage').then((m) => ({ default: m.ComparePage })),
);
const GuidePage = lazy(() => import('./pages/GuidePage').then((m) => ({ default: m.GuidePage })));

function RouteFallback() {
  return (
    <main id="main" className="wrap car-main" aria-busy="true">
      <div className="skeleton-line short" />
      <div className="skeleton-card" style={{ marginTop: 16 }}>
        <div className="skeleton-media" />
      </div>
    </main>
  );
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' });
  }, [pathname]);
  return null;
}

function AppShell() {
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();

  return (
    <div className="page-shell">
      <a className="skip-link" href="#main">
        Lewati ke konten utama
      </a>
      <ScrollToTop />
      <Header theme={theme} onToggleTheme={toggleTheme} />
      <AnimatePresence mode="wait">
        <Suspense fallback={<RouteFallback />}>
          <Routes location={location} key={location.pathname}>
            <Route path="/" element={<HomePage />} />
            <Route path="/car/:slug" element={<CarDetailPage />} />
            <Route path="/car/:slug/" element={<CarDetailPage />} />
            <Route path="/boxes" element={<BoxesPage />} />
            <Route path="/boxes/" element={<BoxesPage />} />
            <Route path="/compare" element={<ComparePage />} />
            <Route path="/compare/" element={<ComparePage />} />
            <Route path="/guide" element={<GuidePage />} />
            <Route path="/guide/" element={<GuidePage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </Suspense>
      </AnimatePresence>
      <Footer />
    </div>
  );
}

export function App() {
  return (
    <LazyMotion features={domAnimation}>
      <MotionConfig reducedMotion="user">
        <BrowserRouter>
          <AppShell />
        </BrowserRouter>
      </MotionConfig>
    </LazyMotion>
  );
}
