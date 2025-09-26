
import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import styled, { keyframes } from 'styled-components';
import { Map, Download, Building, Users, MapPin, CheckCircle } from 'lucide-react';
import api from '../services/api';

const fadeIn = keyframes`
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
`;

const shimmer = keyframes`
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
`;

const HeroContainer = styled.div`
  text-align: center;
  padding: 3rem 0;
  background: white;
  border-radius: 12px;
  margin: 2rem 0;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
  animation: ${fadeIn} 0.6s ease;
`;

const HeroTitle = styled.h1`
  font-size: 2.5rem;
  font-weight: 700;
  color: #111827;
  margin-bottom: 1rem;

  @media (max-width: 768px) {
    font-size: 2rem;
  }
`;

const HeroSubtitle = styled.p`
  font-size: 1.25rem;
  color: #6B7280;
  margin-bottom: 2rem;
  font-weight: 400;
`;

const CTAButtons = styled.div`
  display: flex;
  gap: 1rem;
  justify-content: center;
  margin: 2rem 0;

  @media (max-width: 768px) {
    flex-direction: column;
    align-items: center;
  }
`;

const CTAButton = styled.button`
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 2rem;
  font-size: 1rem;
  border-radius: 8px;
  min-width: 180px;
  justify-content: center;
`;

const KPIContainer = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 1.5rem;
  margin: 2rem 0;
  max-width: 800px;
  margin-left: auto;
  margin-right: auto;
`;

const KPICard = styled.div`
  background: white;
  padding: 1.5rem;
  border-radius: 12px;
  text-align: center;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.1);
  transition: transform 0.2s ease;

  &:hover {
    transform: translateY(-2px);
  }
`;

const KPINumber = styled.div`
  font-size: 2.5rem;
  font-weight: 700;
  color: #2563EB;
  line-height: 1;
  margin-bottom: 0.5rem;
`;

const KPILabel = styled.div`
  font-size: 0.875rem;
  color: #6B7280;
  font-weight: 500;
`;

const KPIIcon = styled.div`
  margin-bottom: 0.5rem;
  color: #2563EB;
  display: flex;
  justify-content: center;
`;

const Skeleton = styled.div`
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  animation: ${shimmer} 1.5s infinite;
  border-radius: 4px;
  height: ${props => props.height || '20px'};
  width: ${props => props.width || '100%'};
`;

const DataSummary = styled.div`
  background: white;
  padding: 2rem;
  border-radius: 12px;
  margin: 2rem 0;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
`;

const NoDataMessage = styled.div`
  text-align: center;
  padding: 2rem;
  background: #F9FAFB;
  border-radius: 8px;
  margin: 2rem 0;
  color: #6B7280;
`;

function HomePage() {
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [citData, setCitData] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      // Simular skeleton loading
      await new Promise(resolve => setTimeout(resolve, 300));
      
      const [statsResponse, citResponse] = await Promise.all([
        api.get('/api/stats'),
        api.get('/api/cit-data')
      ]);
      
      setStats(statsResponse.data);
      setCitData(citResponse.data.data);
    } catch (error) {
      console.error('Error cargando datos:', error);
      // Datos por defecto en caso de error
      setStats({
        cit_activos: 0,
        total_sedes_activas: 0,
        total_municipios_activos: 0,
        porcentaje_geocodificado: 0
      });
    } finally {
      setLoading(false);
    }
  };

  const renderKPIs = () => {
    if (loading) {
      return (
        <KPIContainer>
          {[1, 2, 3, 4].map(i => (
            <KPICard key={i}>
              <KPIIcon><Skeleton width="24px" height="24px" /></KPIIcon>
              <Skeleton height="40px" width="60px" style={{ margin: '0 auto 8px' }} />
              <Skeleton height="16px" width="80px" style={{ margin: '0 auto' }} />
            </KPICard>
          ))}
        </KPIContainer>
      );
    }

    return (
      <KPIContainer>
        <KPICard>
          <KPIIcon><Building size={24} /></KPIIcon>
          <KPINumber>{stats?.cit_activos || 0}</KPINumber>
          <KPILabel>CIT Activos</KPILabel>
        </KPICard>
        
        <KPICard>
          <KPIIcon><MapPin size={24} /></KPIIcon>
          <KPINumber>{stats?.total_sedes_activas || 0}</KPINumber>
          <KPILabel>Sedes</KPILabel>
        </KPICard>
        
        <KPICard>
          <KPIIcon><Users size={24} /></KPIIcon>
          <KPINumber>{stats?.total_municipios_activos || 0}</KPINumber>
          <KPILabel>Municipios</KPILabel>
        </KPICard>
        
        <KPICard>
          <KPIIcon><CheckCircle size={24} /></KPIIcon>
          <KPINumber>{Math.round(stats?.porcentaje_geocodificado || 0)}%</KPINumber>
          <KPILabel>Ubicaciones listas</KPILabel>
        </KPICard>
      </KPIContainer>
    );
  };

  return (
    <div>
      <HeroContainer>
        <HeroTitle>🏢 Mapa CIT</HeroTitle>
        <HeroSubtitle>Explora las áreas de influencia y descarga el mapa</HeroSubtitle>
        
        <CTAButtons>
          <CTAButton 
            className="btn-primary"
            onClick={() => navigate('/mapa')}
          >
            <Map size={18} />
            Ver Mapa
          </CTAButton>
          
          <CTAButton 
            className="btn-secondary"
            onClick={() => navigate('/exportar')}
          >
            <Download size={18} />
            Exportar HTML
          </CTAButton>
        </CTAButtons>
      </HeroContainer>

      {renderKPIs()}

      {citData.length > 0 ? (
        <DataSummary>
          <h3 style={{ marginBottom: '1rem', color: '#2563EB' }}>📊 Datos Disponibles</h3>
          {citData.map((cit, index) => (
            <div key={index} style={{
              background: '#F9FAFB',
              padding: '1rem',
              borderRadius: '8px',
              marginBottom: '0.5rem',
              borderLeft: '4px solid #2563EB'
            }}>
              <h4 style={{ color: '#2563EB', marginBottom: '0.5rem' }}>
                {cit.nombre_cit}
              </h4>
              <div style={{
                display: 'flex',
                gap: '1rem',
                fontSize: '0.875rem',
                color: '#6B7280',
                flexWrap: 'wrap'
              }}>
                <span><strong>{cit.total_sedes || 0}</strong> sedes</span>
                <span><strong>{cit.total_municipios || 0}</strong> municipios</span>
                <span>Cargado: {new Date(cit.fecha_carga).toLocaleDateString()}</span>
              </div>
            </div>
          ))}
        </DataSummary>
      ) : (
        <NoDataMessage>
          <h3 style={{ color: '#6B7280', marginBottom: '0.5rem' }}>📁 No hay datos cargados</h3>
          <p>Accede al panel de administración para cargar archivos Excel</p>
        </NoDataMessage>
      )}
    </div>
  );
}

export default HomePage;
