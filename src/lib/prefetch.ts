import { loadCatalog, loadGameData } from './catalog';

export const loadCarDetailPage = () => import('../pages/CarDetailPage');
export const loadLeaksPage = () => import('../pages/LeaksPage');
export const loadBoxesPage = () => import('../pages/BoxesPage');
export const loadRimsPage = () => import('../pages/RimsPage');
export const loadComparePage = () => import('../pages/ComparePage');
export const loadFreecamPage = () => import('../pages/FreecamPage');

export function prefetchRoute(path: string): void {
  if (path === '/') {
    void loadCatalog().catch(() => {});
    return;
  }
  if (path.startsWith('/leaks')) {
    void loadLeaksPage();
    void loadCatalog().catch(() => {});
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/boxes')) {
    void loadBoxesPage();
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/rims')) {
    void loadRimsPage();
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/compare')) {
    void loadComparePage();
    void loadCatalog().catch(() => {});
    void loadGameData().catch(() => {});
    return;
  }
  if (path.startsWith('/freecam')) {
    void loadFreecamPage();
  }
}
