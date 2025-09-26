
const API_BASE_URL = process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : '';

export const api = {
  // Obtener estadísticas
  getStats: async () => {
    const response = await fetch(`${API_BASE_URL}/api/stats`);
    return response.json();
  },

  // Obtener datos del mapa
  getMapData: async () => {
    const response = await fetch(`${API_BASE_URL}/api/map-data`);
    return response.json();
  },

  // Obtener todos los CITs
  getCITs: async () => {
    const response = await fetch(`${API_BASE_URL}/api/cits`);
    return response.json();
  },

  // Login de admin
  adminLogin: async (code) => {
    const formData = new FormData();
    formData.append('code', code);
    
    const response = await fetch(`${API_BASE_URL}/api/admin/login`, {
      method: 'POST',
      body: formData
    });
    
    if (!response.ok) {
      throw new Error('Login failed');
    }
    
    return response.json();
  },

  // Subir archivo Excel
  uploadExcel: async (file, citName, radius) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('cit_name', citName);
    formData.append('radius_km', radius);

    const response = await fetch(`${API_BASE_URL}/api/admin/upload`, {
      method: 'POST',
      body: formData
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Upload failed');
    }

    return response.json();
  },

  // Eliminar CIT
  deleteCIT: async (citName) => {
    const response = await fetch(`${API_BASE_URL}/api/admin/cit/${encodeURIComponent(citName)}`, {
      method: 'DELETE'
    });

    if (!response.ok) {
      throw new Error('Delete failed');
    }

    return response.json();
  },

  // Exportar HTML
  exportHTML: async () => {
    const response = await fetch(`${API_BASE_URL}/api/export/html`);
    
    if (!response.ok) {
      throw new Error('Export failed');
    }
    
    return response.blob();
  }
};

export default api;
