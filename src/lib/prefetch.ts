import { loadCatalog, loadGameData } from './catalog';

export const loadCarDetailPage = () => import('../pages/CarDetailPage');
export const loadBoxesPage = () => import('../pages/BoxesPage');
export const loadComparePage = () => import('../pages/ComparePage');
export const loadGuidePage = () => import('../pages/GuidePage');

export function prefetchRoute(path: string): void {
  if (path === '/') {
    void loadCatalog().catch(() => {});
    return;
  }
  if (path.startsWith('/boxes')) {
    void loadBoxesPage();
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/compare')) {
    void loadComparePage();
    void loadCatalog().catch(() => {});
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/guide')) {
    void loadGuidePage();
    void loadCatalog().catch(() => {});
    void loadGameData().catch(() => {});
  }
}
