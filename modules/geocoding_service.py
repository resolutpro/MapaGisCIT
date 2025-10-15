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
        self.delay_between_requests = 0.6  # Respetar límites de Nominatim (optimizado)
    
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
                'limit': 3,  # Obtener más resultados para mejor selección
                'countrycodes': 'ES',  # Limitar búsqueda a España
                'addressdetails': 1,
                'extratags': 1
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
                    # Seleccionar el mejor resultado basado en tipo de lugar
                    best_result = self._select_best_result(data, location_name)
                    
                    if best_result:
                        lat = float(best_result['lat'])
                        lon = float(best_result['lon'])
                        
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
        
        # Limpiar caracteres problemáticos
        normalized = normalized.replace('(', '').replace(')', '').replace('[', '').replace(']', '')
        
        # Si ya tiene información de provincia o país, mantenerla
        if any(keyword in normalized.lower() for keyword in ['españa', 'spain', 'provincia', 'comunidad']):
            return normalized
        
        # Si no tiene país especificado, añadir España
        if 'españa' not in normalized.lower() and 'spain' not in normalized.lower():
            normalized += ', España'
        
        return normalized
    
    def _select_best_result(self, results: List[dict], original_name: str) -> Optional[dict]:
        """
        Selecciona el mejor resultado de geocodificación basado en el tipo de lugar
        """
        if not results:
            return None
        
        # Prioridades por tipo de lugar (mayor número = mayor prioridad)
        type_priorities = {
            'municipality': 100,
            'city': 95,
            'town': 90,
            'village': 85,
            'administrative': 80,
            'hamlet': 75,
            'suburb': 70,
            'neighbourhood': 65,
            'residential': 60,
            'building': 50,
            'house': 45,
            'address': 40
        }
        
        # Asignar puntuación a cada resultado
        scored_results = []
        for result in results:
            score = 0
            place_type = result.get('type', '').lower()
            osm_type = result.get('osm_type', '').lower()
            place_class = result.get('class', '').lower()
            
            # Puntuación por tipo
            for type_key, priority in type_priorities.items():
                if type_key in place_type or type_key in place_class:
                    score += priority
                    break
            
            # Bonificación si es de tipo relation (generalmente más preciso para municipios)
            if osm_type == 'relation':
                score += 20
            
            # Bonificación si contiene información de dirección detallada
            if 'address' in result and result['address']:
                address = result['address']
                if any(key in address for key in ['municipality', 'city', 'town', 'village']):
                    score += 15
            
            # Penalización por resultados muy genéricos
            display_name = result.get('display_name', '').lower()
            if 'españa' in display_name or 'spain' in display_name:
                # Es bueno que esté en España, pero no debe ser solo España
                name_parts = display_name.split(',')
                if len(name_parts) > 2:  # Tiene información específica además del país
                    score += 10
                else:
                    score -= 20  # Demasiado genérico
            
            scored_results.append((score, result))
        
        # Ordenar por puntuación descendente y devolver el mejor
        scored_results.sort(key=lambda x: x[0], reverse=True)
        
        if scored_results and scored_results[0][0] > 0:
            return scored_results[0][1]
        
        # Si ningún resultado tiene puntuación positiva, devolver el primero
        return results[0]
    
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
