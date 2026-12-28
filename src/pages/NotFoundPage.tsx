import { useEffect } from 'react';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  useEffect(() => {
    document.title = 'Halaman tidak ditemukan | CDID Leak';
  }, []);

  return (
    <main id="main" className="wrap nf-main page-enter">
      <h1 className="nf-title">Halaman tidak ditemukan</h1>
      <p className="nf-desc">Halaman ini tidak tersedia.</p>
      <Link className="btn btn-primary" to="/">
        Kembali ke katalog
      </Link>
    </main>
  );
}
