
import React, { useState, useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Circle } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix para iconos de Leaflet en React
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
});

// Iconos personalizados
const citIcon = new L.Icon({
  iconUrl: 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/marker-icon.png',
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  className: 'cit-marker'
});

const municipioIcon = new L.Icon({
  iconUrl: 'https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/images/marker-icon.png',
  iconSize: [20, 33],
  iconAnchor: [10, 33],
  popupAnchor: [1, -28],
  className: 'municipio-marker'
});

const MapPage = () => {
  const [mapData, setMapData] = useState({
    centers: [],
    areas: [],
    municipalities: []
  });
  const [loading, setLoading] = useState(true);
  const [selectedCIT, setSelectedCIT] = useState('all');

  useEffect(() => {
    fetchMapData();
  }, []);

  const fetchMapData = async () => {
    try {
      const response = await fetch('/api/map-data');
      const data = await response.json();
      setMapData(data);
    } catch (error) {
      console.error('Error fetching map data:', error);
    } finally {
      setLoading(false);
    }
  };

  const getCITNames = () => {
    const citNames = new Set();
    mapData.centers.forEach(center => {
      const citName = center.name.split(' - ')[0].replace('CIT ', '');
      citNames.add(citName);
    });
    return Array.from(citNames);
  };

  const getFilteredData = () => {
    if (selectedCIT === 'all') return mapData;
    
    return {
      centers: mapData.centers.filter(center => 
        center.name.includes(`CIT ${selectedCIT}`)
      ),
      areas: mapData.areas.filter(area => 
        area.cit_name === selectedCIT
      ),
      municipalities: mapData.municipalities.filter(municipality => 
        municipality.cit_name === selectedCIT
      )
    };
  };

  const getMapCenter = () => {
    const filteredData = getFilteredData();
    if (filteredData.centers.length > 0) {
      return [filteredData.centers[0].lat, filteredData.centers[0].lon];
    }
    return [40.4168, -3.7038]; // Madrid por defecto
  };

  if (loading) {
    return (
      <div className="map-page">
        <div className="map-loading">
          <div className="loading-spinner"></div>
          <p>Cargando mapa...</p>
        </div>
      </div>
    );
  }

  const filteredData = getFilteredData();

  return (
    <div className="map-page">
      <div className="map-header">
        <h1>Mapa Interactivo CIT</h1>
        
        <div className="map-controls">
          <select 
            value={selectedCIT} 
            onChange={(e) => setSelectedCIT(e.target.value)}
            className="cit-selector"
          >
            <option value="all">Todos los CIT</option>
            {getCITNames().map(citName => (
              <option key={citName} value={citName}>CIT {citName}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="map-container">
        <MapContainer
          center={getMapCenter()}
          zoom={8}
          style={{ height: '70vh', width: '100%' }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          
          {/* Áreas de influencia */}
          {filteredData.areas.map(area => (
            <Circle
              key={area.id}
              center={[area.center_lat, area.center_lon]}
              radius={area.radius_km * 1000}
              pathOptions={{
                color: '#2563EB',
                fillColor: '#2563EB',
                fillOpacity: 0.1,
                weight: 2
              }}
            >
              <Popup>
                <strong>Área de Influencia</strong><br />
                CIT: {area.cit_name}<br />
                Radio: {area.radius_km} km
              </Popup>
            </Circle>
          ))}
          
          {/* Sedes CIT */}
          {filteredData.centers.map(center => (
            <Marker
              key={center.id}
              position={[center.lat, center.lon]}
              icon={citIcon}
            >
              <Popup>
                <strong>{center.name}</strong><br />
                Tipo: Sede CIT
              </Popup>
            </Marker>
          ))}
          
          {/* Municipios */}
          {filteredData.municipalities.map(municipality => (
            <Marker
              key={municipality.id}
              position={[municipality.lat, municipality.lon]}
              icon={municipioIcon}
            >
              <Popup>
                <strong>{municipality.name}</strong><br />
                CIT: {municipality.cit_name}<br />
                Población: {municipality.population.toLocaleString()}<br />
                Distancia: {municipality.distance_km.toFixed(1)} km<br />
                En área: {municipality.in_influence_area ? 'Sí' : 'No'}
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </div>

      <div className="map-stats">
        <div className="stat-item">
          <span className="stat-label">CITs mostrados:</span>
          <span className="stat-value">{filteredData.centers.length}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">Municipios:</span>
          <span className="stat-value">{filteredData.municipalities.length}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">En área de influencia:</span>
          <span className="stat-value">
            {filteredData.municipalities.filter(m => m.in_influence_area).length}
          </span>
        </div>
      </div>
    </div>
  );
};

export default MapPage;
