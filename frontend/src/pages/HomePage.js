
import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Map, Download, Building2, MapPin, CheckCircle } from 'lucide-react';

const HomePage = () => {
  const [stats, setStats] = useState({
    total_cits: 0,
    total_municipios: 0,
    municipios_geocodificados: 0,
    porcentaje_geocodificado: 0
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await fetch('/api/stats');
      const data = await response.json();
      setStats(data);
    } catch (error) {
      console.error('Error fetching stats:', error);
    } finally {
      setLoading(false);
    }
  };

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

  const KPICard = ({ icon: Icon, label, value, color }) => (
    <div className="kpi-card">
      <div className="kpi-icon" style={{ backgroundColor: color }}>
        <Icon size={24} color="white" />
      </div>
      <div className="kpi-content">
        <div className="kpi-value">{loading ? '...' : value}</div>
        <div className="kpi-label">{label}</div>
      </div>
    </div>
  );

  return (
    <div className="home-page">
      {/* Hero Section */}
      <section className="hero-section">
        <div className="hero-content">
          <h1 className="hero-title">Mapa CIT</h1>
          <p className="hero-subtitle">
            Explora las áreas de influencia y descarga el mapa interactivo
          </p>
          
          <div className="hero-actions">
            <Link to="/mapa" className="cta-button primary">
              <Map size={20} />
              Ver mapa
            </Link>
            
            <button onClick={handleExport} className="cta-button secondary">
              <Download size={20} />
              Exportar HTML
            </button>
          </div>
        </div>
      </section>

      {/* KPIs Section */}
      <section className="kpis-section">
        <div className="kpis-container">
          <KPICard
            icon={Building2}
            label="CITs Activos"
            value={stats.total_cits}
            color="#2563EB"
          />
          
          <KPICard
            icon={MapPin}
            label="Total Municipios"
            value={stats.total_municipios}
            color="#16A34A"
          />
          
          <KPICard
            icon={CheckCircle}
            label="Ubicaciones Listas"
            value={`${stats.porcentaje_geocodificado}%`}
            color="#DC2626"
          />
        </div>
      </section>

      {/* Info Section */}
      <section className="info-section">
        <div className="info-content">
          <h2>¿Qué son los Centros de Innovación Territorial?</h2>
          <p>
            Los CIT son espacios físicos que prestan servicios especializados 
            a los municipios de su área de influencia, promoviendo el desarrollo 
            territorial y la innovación local.
          </p>
          
          <div className="features-grid">
            <div className="feature-item">
              <div className="feature-icon">
                <Map size={24} />
              </div>
              <h3>Mapas Interactivos</h3>
              <p>Visualiza las áreas de influencia de cada CIT de forma intuitiva</p>
            </div>
            
            <div className="feature-item">
              <div className="feature-icon">
                <Download size={24} />
              </div>
              <h3>Exportación HTML</h3>
              <p>Descarga mapas completos para uso offline o presentaciones</p>
            </div>
            
            <div className="feature-item">
              <div className="feature-icon">
                <Building2 size={24} />
              </div>
              <h3>Gestión de Datos</h3>
              <p>Administra la información de CITs y municipios fácilmente</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default HomePage;
