import { Suspense, lazy, useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Footer } from './components/Footer';
import { Header } from './components/Header';
import { useTheme } from './hooks/useTheme';
import {
  loadBoxesPage,
  loadCarDetailPage,
  loadComparePage,
  loadFreecamPage,
  loadLeaksPage,
  loadRimsPage,
} from './lib/prefetch';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';

const CarDetailPage = lazy(() => loadCarDetailPage().then((m) => ({ default: m.CarDetailPage })));
const LeaksPage = lazy(() => loadLeaksPage().then((m) => ({ default: m.LeaksPage })));
const BoxesPage = lazy(() => loadBoxesPage().then((m) => ({ default: m.BoxesPage })));
const RimsPage = lazy(() => loadRimsPage().then((m) => ({ default: m.RimsPage })));
const ComparePage = lazy(() => loadComparePage().then((m) => ({ default: m.ComparePage })));
const FreecamPage = lazy(() => loadFreecamPage().then((m) => ({ default: m.FreecamPage })));

function RouteFallback() {
  return (
    <main id="main" className="wrap car-main" aria-busy="true">
      <div className="skeleton-line short" />
      <div className="skeleton-card mt-md">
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
        Lewati ke konten
      </a>
      <ScrollToTop />
      <Header theme={theme} onToggleTheme={toggleTheme} />
      <Suspense fallback={<RouteFallback />}>
        <Routes location={location} key={location.pathname}>
          <Route path="/" element={<HomePage />} />
          <Route path="/car/:slug" element={<CarDetailPage />} />
          <Route path="/car/:slug/" element={<CarDetailPage />} />
          <Route path="/leaks" element={<LeaksPage />} />
          <Route path="/leaks/" element={<LeaksPage />} />
          <Route path="/boxes" element={<BoxesPage />} />
          <Route path="/boxes/" element={<BoxesPage />} />
          <Route path="/rims" element={<RimsPage />} />
          <Route path="/rims/" element={<RimsPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/compare/" element={<ComparePage />} />
          <Route path="/freecam" element={<FreecamPage />} />
          <Route path="/freecam/" element={<FreecamPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
      <Footer />
    </div>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
}
