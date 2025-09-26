import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Home, Map, Settings, Download } from 'lucide-react';

const Navigation = () => {
  const location = useLocation();

  const handleExport = async () => {
    try {
      const response = await fetch('/api/export/html');
      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `mapa_cit_${new Date().toISOString().split('T')[0]}.html`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
      } else {
        alert('Error al exportar el mapa');
      }
    } catch (error) {
      alert('Error al exportar el mapa');
    }
  };

  return (
    <nav className="navigation">
      <div className="nav-container">
        <div className="nav-brand">
          <h1>Mapa CIT</h1>
          <span className="nav-subtitle">Centros de Innovación Territorial</span>
        </div>

        <div className="nav-links">
          <Link
            to="/"
            className={`nav-link ${location.pathname === '/' ? 'active' : ''}`}
          >
            <Home size={20} />
            <span>Inicio</span>
          </Link>

          <Link
            to="/mapa"
            className={`nav-link ${location.pathname === '/mapa' ? 'active' : ''}`}
          >
            <Map size={20} />
            <span>Mapa</span>
          </Link>

          <button
            onClick={handleExport}
            className="nav-link nav-button"
          >
            <Download size={20} />
            <span>Exportar HTML</span>
          </button>

          <Link
            to="/admin"
            className={`nav-link ${location.pathname === '/admin' ? 'active' : ''}`}
          >
            <Settings size={20} />
            <span>Admin</span>
          </Link>
        </div>
      </div>
    </nav>
  );
};

export default Navigation;