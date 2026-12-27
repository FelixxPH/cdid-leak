import { useEffect } from 'react';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  useEffect(() => {
    document.title = 'Halaman tidak ditemukan | CDID Leak';
  }, []);

  return (
    <main id="main" className="wrap nf-main">
      <h1 className="nf-title">Mobil tidak ditemukan</h1>
      <p className="nf-desc">
        Halaman yang kamu buka tidak ada di database CarData saat ini atau sudah berubah nama.
      </p>
      <Link className="btn btn-primary" to="/">
        Kembali ke katalog
      </Link>
    </main>
  );
}
