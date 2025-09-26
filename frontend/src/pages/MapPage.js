
import React, { useState, useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Circle } from 'react-leaflet';
import { Building2, MapPin } from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';

// Fix para los iconos de Leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

const MapPage = () => {
  const [mapData, setMapData] = useState({
    centers: [],
    areas: [],
    municipalities: []
  });
  const [loading, setLoading] = useState(true);
  const [selectedLayer, setSelectedLayer] = useState('all');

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

  const centerIcon = new L.Icon({
    iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-red.png',
    shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
    iconSize: [25, 41],
    iconAnchor: [12, 41],
    popupAnchor: [1, -34],
    shadowSize: [41, 41]
  });

  const municipalityIcon = new L.Icon({
    iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-blue.png',
    shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
    iconSize: [25, 41],
    iconAnchor: [12, 41],
    popupAnchor: [1, -34],
    shadowSize: [41, 41]
  });

  if (loading) {
    return (
      <div className="map-page">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Cargando mapa...</p>
        </div>
      </div>
    );
  }

  const defaultCenter = mapData.centers.length > 0 
    ? [mapData.centers[0].lat, mapData.centers[0].lon]
    : [40.4168, -3.7038]; // Madrid por defecto

  return (
    <div className="map-page">
      <div className="map-controls">
        <h2>Mapa de CITs</h2>
        <div className="layer-controls">
          <label>
            <input
              type="radio"
              name="layer"
              value="all"
              checked={selectedLayer === 'all'}
              onChange={(e) => setSelectedLayer(e.target.value)}
            />
            Mostrar todo
          </label>
          <label>
            <input
              type="radio"
              name="layer"
              value="centers"
              checked={selectedLayer === 'centers'}
              onChange={(e) => setSelectedLayer(e.target.value)}
            />
            Solo CITs
          </label>
          <label>
            <input
              type="radio"
              name="layer"
              value="areas"
              checked={selectedLayer === 'areas'}
              onChange={(e) => setSelectedLayer(e.target.value)}
            />
            Áreas de influencia
          </label>
        </div>
      </div>

      <div className="map-container">
        <MapContainer
          center={defaultCenter}
          zoom={6}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          {/* CIT Centers */}
          {(selectedLayer === 'all' || selectedLayer === 'centers') &&
            mapData.centers.map((center) => (
              <Marker
                key={center.id}
                position={[center.lat, center.lon]}
                icon={centerIcon}
              >
                <Popup>
                  <div className="popup-content">
                    <h4>{center.name}</h4>
                    <p><strong>Tipo:</strong> Centro CIT</p>
                    <p><strong>Coordenadas:</strong> {center.lat.toFixed(4)}, {center.lon.toFixed(4)}</p>
                  </div>
                </Popup>
              </Marker>
            ))}

          {/* Influence Areas */}
          {(selectedLayer === 'all' || selectedLayer === 'areas') &&
            mapData.areas.map((area) => (
              <Circle
                key={area.id}
                center={[area.center_lat, area.center_lon]}
                radius={area.radius_km * 1000}
                pathOptions={{
                  color: '#2563EB',
                  fillColor: '#2563EB',
                  fillOpacity: 0.1
                }}
              >
                <Popup>
                  <div className="popup-content">
                    <h4>{area.cit_name}</h4>
                    <p><strong>Radio:</strong> {area.radius_km} km</p>
                    <p><strong>Centro:</strong> {area.center_lat.toFixed(4)}, {area.center_lon.toFixed(4)}</p>
                  </div>
                </Popup>
              </Circle>
            ))}

          {/* Municipalities */}
          {selectedLayer === 'all' &&
            mapData.municipalities.map((municipality) => (
              <Marker
                key={municipality.id}
                position={[municipality.lat, municipality.lon]}
                icon={municipalityIcon}
              >
                <Popup>
                  <div className="popup-content">
                    <h4>{municipality.name}</h4>
                    <p><strong>CIT:</strong> {municipality.cit_name}</p>
                    <p><strong>Población:</strong> {municipality.population.toLocaleString()}</p>
                    <p><strong>Distancia:</strong> {municipality.distance_km.toFixed(1)} km</p>
                    <p><strong>En área:</strong> {municipality.in_influence_area ? 'Sí' : 'No'}</p>
                  </div>
                </Popup>
              </Marker>
            ))}
        </MapContainer>
      </div>
    </div>
  );
};

export default MapPage;
