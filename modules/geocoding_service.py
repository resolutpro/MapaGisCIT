import requests
import time
import streamlit as st
from typing import Optional, Tuple, List
from modules.cache_manager import CacheManager

class GeocodingService:
    """
    Servicio de geocodificación usando la API de Nominatim (OpenStreetMap)
    """
    
    def __init__(self, cache_manager: CacheManager):
        self.cache_manager = cache_manager
        self.base_url = "https://nominatim.openstreetmap.org/search"
        self.headers = {
            'User-Agent': 'CIT-Mapper/1.0 (Educational Purpose)'
        }
        self.delay_between_requests = 1.0  # Respetar límites de Nominatim
    
    def geocode_location(self, location_name: str) -> Optional[Tuple[float, float]]:
        """
        Geocodifica una ubicación y devuelve las coordenadas (lat, lng)
        
        Args:
            location_name: Nombre de la ubicación a geocodificar
            
        Returns:
            Tupla (latitud, longitud) o None si no se encuentra
        """
        # Normalizar nombre de ubicación
        normalized_name = self._normalize_location_name(location_name)
        
        # Verificar caché primero
        cached_coords = self.cache_manager.get_coordinates(normalized_name)
        if cached_coords:
            return cached_coords
        
        try:
            # Parámetros para la consulta
            params = {
                'q': normalized_name,
                'format': 'json',
                'limit': 1,
                'countrycodes': 'ES',  # Limitar búsqueda a España
                'addressdetails': 1
            }
            
            # Realizar solicitud
            response = requests.get(
                self.base_url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                
                if data and len(data) > 0:
                    result = data[0]
                    lat = float(result['lat'])
                    lon = float(result['lon'])
                    
                    coords = (lat, lon)
                    
                    # Guardar en caché
                    self.cache_manager.save_coordinates(normalized_name, coords)
                    
                    # Esperar antes de la siguiente solicitud
                    time.sleep(self.delay_between_requests)
                    
                    return coords
                else:
                    st.warning(f"⚠️ No se encontraron resultados para: {location_name}")
                    
            else:
                st.error(f"❌ Error en API Nominatim: {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            st.error(f"❌ Error de conexión: {str(e)}")
        except Exception as e:
            st.error(f"❌ Error geocodificando {location_name}: {str(e)}")
        
        # Esperar antes de la siguiente solicitud incluso en caso de error
        time.sleep(self.delay_between_requests)
        return None
    
    def geocode_batch(self, locations: List[str]) -> List[Tuple[str, Optional[Tuple[float, float]]]]:
        """
        Geocodifica múltiples ubicaciones en lote
        
        Args:
            locations: Lista de nombres de ubicaciones
            
        Returns:
            Lista de tuplas (nombre, coordenadas)
        """
        results = []
        
        for i, location in enumerate(locations):
            st.write(f"Geocodificando {i+1}/{len(locations)}: {location}")
            coords = self.geocode_location(location)
            results.append((location, coords))
        
        return results
    
    def _normalize_location_name(self, location_name: str) -> str:
        """
        Normaliza el nombre de la ubicación para mejorar la búsqueda
        """
        normalized = location_name.strip()
        
        # Si no tiene país especificado, añadir España
        if 'españa' not in normalized.lower() and 'spain' not in normalized.lower():
            normalized += ', España'
        
        return normalized
    
    def get_cache_stats(self) -> dict:
        """
        Obtiene estadísticas del caché de geocodificación
        """
        cache_data = self.cache_manager.load_cache()
        return {
            'total_cached': len(cache_data),
            'cache_file_exists': self.cache_manager.cache_file_exists()
        }
    
    def clear_cache(self) -> bool:
        """
        Limpia el caché de geocodificación
        """
        return self.cache_manager.clear_cache()
