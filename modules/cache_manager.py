import json
import os
from typing import Dict, Tuple, Optional
import streamlit as st

class CacheManager:
    """
    Gestor de caché para coordenadas geocodificadas
    """
    
    def __init__(self, cache_file: str = "cache/coordinates_cache.json"):
        self.cache_file = cache_file
        self.cache_dir = os.path.dirname(cache_file)
        
        # Crear directorio si no existe
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Inicializar archivo de caché si no existe
        if not os.path.exists(self.cache_file):
            self._create_empty_cache()
    
    def _create_empty_cache(self):
        """
        Crea un archivo de caché vacío
        """
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump({}, f, ensure_ascii=False, indent=2)
        except Exception as e:
            st.error(f"❌ Error creando archivo de caché: {str(e)}")
    
    def load_cache(self) -> Dict[str, Tuple[float, float]]:
        """
        Carga el caché desde el archivo
        
        Returns:
            Diccionario con ubicaciones y sus coordenadas
        """
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Convertir listas a tuplas
                    return {k: tuple(v) for k, v in data.items()}
            return {}
        except Exception as e:
            st.warning(f"⚠️ Error cargando caché: {str(e)}")
            return {}
    
    def save_cache(self, cache_data: Dict[str, Tuple[float, float]]):
        """
        Guarda el caché en el archivo
        
        Args:
            cache_data: Diccionario con ubicaciones y coordenadas
        """
        try:
            # Convertir tuplas a listas para JSON
            data_to_save = {k: list(v) for k, v in cache_data.items()}
            
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(data_to_save, f, ensure_ascii=False, indent=2)
        except Exception as e:
            st.error(f"❌ Error guardando caché: {str(e)}")
    
    def get_coordinates(self, location_name: str) -> Optional[Tuple[float, float]]:
        """
        Obtiene coordenadas del caché para una ubicación
        
        Args:
            location_name: Nombre de la ubicación
            
        Returns:
            Tupla (latitud, longitud) o None si no está en caché
        """
        cache_data = self.load_cache()
        normalized_name = self._normalize_key(location_name)
        return cache_data.get(normalized_name)
    
    def save_coordinates(self, location_name: str, coordinates: Tuple[float, float]):
        """
        Guarda coordenadas en el caché
        
        Args:
            location_name: Nombre de la ubicación
            coordinates: Tupla (latitud, longitud)
        """
        cache_data = self.load_cache()
        normalized_name = self._normalize_key(location_name)
        cache_data[normalized_name] = coordinates
        self.save_cache(cache_data)
    
    def _normalize_key(self, location_name: str) -> str:
        """
        Normaliza el nombre de ubicación para usarlo como clave de caché
        
        Args:
            location_name: Nombre original
            
        Returns:
            Nombre normalizado
        """
        return location_name.lower().strip()
    
    def cache_file_exists(self) -> bool:
        """
        Verifica si el archivo de caché existe
        
        Returns:
            True si existe el archivo
        """
        return os.path.exists(self.cache_file)
    
    def get_cache_size(self) -> int:
        """
        Obtiene el número de entradas en el caché
        
        Returns:
            Número de ubicaciones en caché
        """
        cache_data = self.load_cache()
        return len(cache_data)
    
    def clear_cache(self) -> bool:
        """
        Limpia todo el caché
        
        Returns:
            True si se limpió correctamente
        """
        try:
            self._create_empty_cache()
            st.success("✅ Caché limpiado correctamente")
            return True
        except Exception as e:
            st.error(f"❌ Error limpiando caché: {str(e)}")
            return False
    
    def remove_location(self, location_name: str) -> bool:
        """
        Elimina una ubicación específica del caché
        
        Args:
            location_name: Nombre de la ubicación a eliminar
            
        Returns:
            True si se eliminó correctamente
        """
        try:
            cache_data = self.load_cache()
            normalized_name = self._normalize_key(location_name)
            
            if normalized_name in cache_data:
                del cache_data[normalized_name]
                self.save_cache(cache_data)
                return True
            return False
        except Exception as e:
            st.error(f"❌ Error eliminando ubicación del caché: {str(e)}")
            return False
    
    def get_cache_stats(self) -> Dict[str, any]:
        """
        Obtiene estadísticas del caché
        
        Returns:
            Diccionario con estadísticas
        """
        try:
            cache_data = self.load_cache()
            file_size = os.path.getsize(self.cache_file) if os.path.exists(self.cache_file) else 0
            
            return {
                'total_locations': len(cache_data),
                'file_size_bytes': file_size,
                'file_size_kb': round(file_size / 1024, 2),
                'file_exists': self.cache_file_exists(),
                'cache_file_path': self.cache_file
            }
        except Exception as e:
            st.error(f"❌ Error obteniendo estadísticas: {str(e)}")
            return {}
    
    def export_cache(self) -> str:
        """
        Exporta el caché como texto legible
        
        Returns:
            String con el contenido del caché
        """
        try:
            cache_data = self.load_cache()
            if not cache_data:
                return "Caché vacío"
            
            export_text = "# Caché de Coordenadas CIT Mapper\n\n"
            for location, coords in cache_data.items():
                export_text += f"{location}: {coords[0]:.6f}, {coords[1]:.6f}\n"
            
            return export_text
        except Exception as e:
            return f"Error exportando caché: {str(e)}"
