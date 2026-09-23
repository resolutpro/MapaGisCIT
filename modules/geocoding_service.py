import requests
import time
import logging
import os
from typing import List, Optional, Protocol, Tuple
from urllib.parse import urlparse


LOGGER = logging.getLogger("cit_mapper.geocoding")
MAX_RESPONSE_BYTES = 1_000_000


class CoordinateCache(Protocol):
    def get_coordinates(self, location_name: str) -> Optional[Tuple[float, float]]: ...
    def save_coordinates(self, location_name: str, coordinates: Tuple[float, float]) -> bool: ...

class GeocodingService:
    """
    Servicio de geocodificación usando la API de Nominatim (OpenStreetMap)
    """
    
    def __init__(self, coordinate_cache: CoordinateCache):
        self.coordinate_cache = coordinate_cache
        self.base_url = os.getenv(
            "GEOCODING_API_URL", "https://nominatim.openstreetmap.org/search"
        ).strip()
        parsed_url = urlparse(self.base_url)
        production = os.getenv("APP_ENV", "production").strip().lower() not in {"development", "test"}
        if not parsed_url.netloc or parsed_url.username or parsed_url.password:
            raise RuntimeError("GEOCODING_API_URL no es una URL válida")
        if production and parsed_url.scheme != "https":
            raise RuntimeError("GEOCODING_API_URL debe usar HTTPS en producción")
        legal_url = os.getenv("LEGAL_NOTICE_URL", "").strip()
        user_agent = os.getenv("GEOCODING_USER_AGENT", "").strip()
        if not user_agent:
            user_agent = f"CIT-Mapper/3.0 (+{legal_url})" if legal_url else "CIT-Mapper/3.0"
        self.headers = {
            "User-Agent": user_agent,
            "Accept": "application/json",
        }
        self.delay_between_requests = float(os.getenv("GEOCODING_DELAY_SECONDS", "1.1"))
        if not 1.0 <= self.delay_between_requests <= 30.0:
            raise RuntimeError("GEOCODING_DELAY_SECONDS debe estar entre 1 y 30 segundos")
    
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
        cached_coords = self.coordinate_cache.get_coordinates(normalized_name)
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
                timeout=(3.05, 10),
                allow_redirects=False,
            )
            
            if response.status_code == 200:
                if len(response.content) > MAX_RESPONSE_BYTES:
                    raise ValueError("Respuesta de geocodificación demasiado grande")
                data = response.json()
                if not isinstance(data, list):
                    raise ValueError("Formato de respuesta inesperado")
                
                if data and len(data) > 0:
                    # Seleccionar el mejor resultado basado en tipo de lugar
                    best_result = self._select_best_result(data, location_name)
                    
                    if best_result:
                        lat = float(best_result['lat'])
                        lon = float(best_result['lon'])
                        
                        coords = (lat, lon)
                        
                        # Guardar en caché
                        self.coordinate_cache.save_coordinates(normalized_name, coords)
                        
                        # Esperar antes de la siguiente solicitud
                        time.sleep(self.delay_between_requests)
                        
                        return coords
                else:
                    LOGGER.info("Nominatim no devolvió resultados")
                    
            else:
                LOGGER.warning("Nominatim devolvió el estado %s", response.status_code)
                
        except requests.exceptions.RequestException as exc:
            LOGGER.warning("Error de conexión con Nominatim: %s", exc)
        except (TypeError, ValueError, KeyError) as exc:
            LOGGER.warning("Respuesta de Nominatim no válida: %s", exc)
        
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
        
        for location in locations:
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
        return {
            "persistent": True,
        }
    
    def clear_cache(self) -> bool:
        """No se expone borrado masivo desde el servicio de geocodificación."""
        return False
