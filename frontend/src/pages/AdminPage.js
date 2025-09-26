
import React, { useState, useEffect } from 'react';
import { Upload, Trash2, Lock, CheckCircle } from 'lucide-react';

const AdminPage = () => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [adminCode, setAdminCode] = useState('');
  const [error, setError] = useState('');
  const [cits, setCits] = useState([]);
  const [uploadData, setUploadData] = useState({
    file: null,
    citName: '',
    radius: 50
  });
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (isAuthenticated) {
      fetchCITs();
    }
  }, [isAuthenticated]);

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      const formData = new FormData();
      formData.append('code', adminCode);
      
      const response = await fetch('/api/admin/login', {
        method: 'POST',
        body: formData
      });
      
      if (response.ok) {
        setIsAuthenticated(true);
        setError('');
        setAdminCode('');
      } else {
        setError('Código incorrecto. Inténtalo de nuevo.');
      }
    } catch (error) {
      setError('Error de conexión');
    }
  };

  const fetchCITs = async () => {
    try {
      const response = await fetch('/api/cits');
      const data = await response.json();
      setCits(Object.entries(data.cits || {}));
    } catch (error) {
      console.error('Error fetching CITs:', error);
    }
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!uploadData.file || !uploadData.citName) {
      alert('Por favor completa todos los campos');
      return;
    }

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', uploadData.file);
      formData.append('cit_name', uploadData.citName);
      formData.append('radius_km', uploadData.radius);

      const response = await fetch('/api/admin/upload', {
        method: 'POST',
        body: formData
      });

      if (response.ok) {
        const result = await response.json();
        alert(`CIT subido correctamente: ${result.message}`);
        setUploadData({ file: null, citName: '', radius: 50 });
        fetchCITs();
      } else {
        const error = await response.json();
        alert(`Error: ${error.detail}`);
      }
    } catch (error) {
      alert('Error subiendo archivo');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (citName) => {
    if (!confirm(`¿Estás seguro de eliminar el CIT "${citName}"?`)) {
      return;
    }

    try {
      const response = await fetch(`/api/admin/cit/${encodeURIComponent(citName)}`, {
        method: 'DELETE'
      });

      if (response.ok) {
        alert('CIT eliminado correctamente');
        fetchCITs();
      } else {
        alert('Error eliminando CIT');
      }
    } catch (error) {
      alert('Error eliminando CIT');
    }
  };

  if (!isAuthenticated) {
    return (
      <div className="admin-page">
        <div className="admin-login">
          <div className="login-card">
            <div className="login-header">
              <Lock size={32} />
              <h2>Panel de Administración</h2>
              <p>Introduce tu código de administración</p>
            </div>
            
            <form onSubmit={handleLogin} className="login-form">
              <input
                type="password"
                value={adminCode}
                onChange={(e) => setAdminCode(e.target.value)}
                placeholder="Código de administración"
                className="admin-input"
                required
              />
              
              {error && <div className="error-message">{error}</div>}
              
              <button type="submit" className="login-button">
                Acceder
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-page">
      <div className="admin-header">
        <h1>Panel de Administración</h1>
        <div className="admin-status">
          <CheckCircle size={16} />
          <span>Autenticado</span>
        </div>
      </div>

      {/* Formulario de subida */}
      <section className="upload-section">
        <h2>Subir Nuevo CIT</h2>
        <form onSubmit={handleUpload} className="upload-form">
          <div className="form-group">
            <label>Archivo Excel:</label>
            <input
              type="file"
              accept=".xlsx,.xls"
              onChange={(e) => setUploadData({...uploadData, file: e.target.files[0]})}
              className="file-input"
              required
            />
          </div>
          
          <div className="form-group">
            <label>Nombre del CIT:</label>
            <input
              type="text"
              value={uploadData.citName}
              onChange={(e) => setUploadData({...uploadData, citName: e.target.value})}
              placeholder="Ej: Madrid Norte"
              className="admin-input"
              required
            />
          </div>
          
          <div className="form-group">
            <label>Radio de influencia (km):</label>
            <input
              type="number"
              value={uploadData.radius}
              onChange={(e) => setUploadData({...uploadData, radius: parseFloat(e.target.value)})}
              min="1"
              max="200"
              className="admin-input"
              required
            />
          </div>
          
          <button 
            type="submit" 
            className="upload-button"
            disabled={uploading}
          >
            {uploading ? (
              <>
                <div className="spinner"></div>
                Procesando...
              </>
            ) : (
              <>
                <Upload size={16} />
                Subir CIT
              </>
            )}
          </button>
        </form>
      </section>

      {/* Lista de CITs */}
      <section className="cits-section">
        <h2>CITs Existentes</h2>
        {cits.length === 0 ? (
          <p className="no-data">No hay CITs cargados</p>
        ) : (
          <div className="cits-grid">
            {cits.map(([citName, citData]) => (
              <div key={citName} className="cit-card">
                <div className="cit-header">
                  <h3>CIT {citName}</h3>
                  <button
                    onClick={() => handleDelete(citName)}
                    className="delete-button"
                    title="Eliminar CIT"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
                
                <div className="cit-stats">
                  <div className="stat">
                    <span className="stat-label">Sedes:</span>
                    <span className="stat-value">{citData.sedes?.length || 0}</span>
                  </div>
                  <div className="stat">
                    <span className="stat-label">Municipios:</span>
                    <span className="stat-value">{citData.municipios?.length || 0}</span>
                  </div>
                  <div className="stat">
                    <span className="stat-label">En área:</span>
                    <span className="stat-value">
                      {citData.municipios?.filter(m => m.en_area_influencia).length || 0}
                    </span>
                  </div>
                </div>
                
                {citData.fecha_subida && (
                  <div className="cit-date">
                    Subido: {new Date(citData.fecha_subida).toLocaleDateString()}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};

export default AdminPage;
