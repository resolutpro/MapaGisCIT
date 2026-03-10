import math
from typing import Tuple, List, Dict
import streamlit as st

class InfluenceCalculator:
    """
    Calculadora de áreas de influencia y distancias geográficas
    """
    
    def __init__(self):
        # Radio de la Tierra en kilómetros
        self.earth_radius_km = 6371.0
    
    def calculate_distance(self, coord1: Tuple[float, float], coord2: Tuple[float, float]) -> float:
        """
        Calcula la distancia en línea recta entre dos coordenadas usando la fórmula de Haversine
        
        Args:
            coord1: Tupla (latitud, longitud) del primer punto
            coord2: Tupla (latitud, longitud) del segundo punto
            
        Returns:
            Distancia en kilómetros
        """
        lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
        lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
        
        # Diferencias
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        # Fórmula de Haversine
        a = (math.sin(dlat/2)**2 + 
             math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2)
        c = 2 * math.asin(math.sqrt(a))
        
        distance = self.earth_radius_km * c
        return distance
    
    def is_within_influence_area(self, sede_coords: Tuple[float, float], 
                                municipio_coords: Tuple[float, float],
                                radius_km: float) -> bool:
        """
        Determina si un municipio está dentro del área de influencia
        
        Args:
            sede_coords: Coordenadas de la sede CIT
            municipio_coords: Coordenadas del municipio
            radius_km: Radio del área de influencia en kilómetros
            
        Returns:
            True si está dentro del área de influencia
        """
        distance = self.calculate_distance(sede_coords, municipio_coords)
        return distance <= radius_km
    
    def calculate_influence_area_bounds(self, center_coords: Tuple[float, float], 
                                      radius_km: float) -> Dict[str, float]:
        """
        Calcula los límites geográficos de un área de influencia circular
        
        Args:
            center_coords: Coordenadas del centro
            radius_km: Radio en kilómetros
            
        Returns:
            Diccionario con límites norte, sur, este, oeste
        """
        lat, lon = center_coords
        
        # Aproximación: 1 grado de latitud ≈ 111 km
        # 1 grado de longitud ≈ 111 km * cos(latitud)
        lat_offset = radius_km / 111.0
        lon_offset = radius_km / (111.0 * math.cos(math.radians(lat)))
        
        return {
            'north': lat + lat_offset,
            'south': lat - lat_offset,
            'east': lon + lon_offset,
            'west': lon - lon_offset
        }
    
    def classify_municipalities(self, municipios: List[Dict], 
                              sede_coords: Tuple[float, float],
                              radius_km: float,
                              population_limit: int = 5000) -> Dict[str, List[Dict]]:
        """
        Clasifica municipios según criterios de área de influencia
        
        Args:
            municipios: Lista de municipios con sus datos
            sede_coords: Coordenadas de la sede CIT
            radius_km: Radio del área de influencia
            population_limit: Límite de población para estar en área de influencia
            
        Returns:
            Diccionario con municipios clasificados
        """
        dentro_area = []
        fuera_area = []
        
        for municipio in municipios:
            if 'coordenadas' not in municipio:
                fuera_area.append(municipio)
                continue
            
            # Calcular distancia
            distance = self.calculate_distance(sede_coords, municipio['coordenadas'])
            municipio['distancia_km'] = round(distance, 2)
            
            # Aplicar criterios: distancia < radius_km Y población < population_limit
            poblacion = municipio.get('poblacion', 0)
            
            if distance <= radius_km and poblacion < population_limit:
                municipio['en_area_influencia'] = True
                dentro_area.append(municipio)
            else:
                municipio['en_area_influencia'] = False
                fuera_area.append(municipio)
        
        return {
            'dentro_area': dentro_area,
            'fuera_area': fuera_area
        }
    
    def calculate_coverage_statistics(self, clasificacion: Dict[str, List[Dict]]) -> Dict:
        """
        Calcula estadísticas de cobertura del área de influencia
        
        Args:
            clasificacion: Resultado de classify_municipalities
            
        Returns:
            Diccionario con estadísticas
        """
        dentro = clasificacion['dentro_area']
        fuera = clasificacion['fuera_area']
        total = len(dentro) + len(fuera)
        
        # Población total
        poblacion_dentro = sum(m.get('poblacion', 0) for m in dentro)
        poblacion_fuera = sum(m.get('poblacion', 0) for m in fuera)
        poblacion_total = poblacion_dentro + poblacion_fuera
        
        # Distancias
        distancias_dentro = [m.get('distancia_km', 0) for m in dentro if 'distancia_km' in m]
        distancias_fuera = [m.get('distancia_km', 0) for m in fuera if 'distancia_km' in m]
        
        return {
            'total_municipios': total,
            'municipios_dentro': len(dentro),
            'municipios_fuera': len(fuera),
            'porcentaje_cobertura': round((len(dentro) / total * 100) if total > 0 else 0, 2),
            'poblacion_total': poblacion_total,
            'poblacion_dentro': poblacion_dentro,
            'poblacion_fuera': poblacion_fuera,
            'porcentaje_poblacion_cubierta': round((poblacion_dentro / poblacion_total * 100) if poblacion_total > 0 else 0, 2),
            'distancia_media_dentro': round(sum(distancias_dentro) / len(distancias_dentro), 2) if len(distancias_dentro) > 0 else 0,
            'distancia_media_fuera': round(sum(distancias_fuera) / len(distancias_fuera), 2) if len(distancias_fuera) > 0 else 0,
            'distancia_maxima_dentro': max(distancias_dentro) if len(distancias_dentro) > 0 else 0,
            'distancia_minima_fuera': min(distancias_fuera) if len(distancias_fuera) > 0 else 0
        }
    
    def suggest_optimal_radius(self, municipios: List[Dict], 
                             sede_coords: Tuple[float, float],
                             target_coverage: float = 0.8) -> float:
        """
        Sugiere un radio óptimo para alcanzar un porcentaje de cobertura objetivo
        
        Args:
            municipios: Lista de municipios con coordenadas
            sede_coords: Coordenadas de la sede
            target_coverage: Porcentaje de cobertura objetivo (0.0 a 1.0)
            
        Returns:
            Radio sugerido en kilómetros
        """
        if not municipios:
            return 30.0  # Valor por defecto
        
        # Calcular distancias de todos los municipios
        distancias = []
        for municipio in municipios:
            if 'coordenadas' in municipio:
                distance = self.calculate_distance(sede_coords, municipio['coordenadas'])
                distancias.append(distance)
        
        if not distancias:
            return 30.0
        
        # Ordenar distancias
        distancias.sort()
        
        # Encontrar radio que cubra el porcentaje objetivo
        target_index = int(len(distancias) * target_coverage)
        if target_index >= len(distancias):
            target_index = len(distancias) - 1
        
        suggested_radius = distancias[target_index]
        
        # Redondear a múltiplo de 5
        return round(suggested_radius / 5) * 5
    
    def calcular_influencia(self, municipios: List[Dict], sedes: List[Dict], radio_km: float = None) -> List[Dict]:
        """
        Calcula el área de influencia asignando cada municipio a la sede más cercana.
        
        Si radio_km es None: todos los municipios del Excel se incluyen (comportamiento original).
        Si radio_km tiene valor: solo se incluyen municipios dentro de ese radio de su sede más cercana.
        
        Args:
            municipios: Lista de municipios con coordenadas
            sedes: Lista de sedes CIT con coordenadas
            radio_km: Radio en km para filtrar municipios (None = sin filtro)
            
        Returns:
            Lista de municipios dentro del área de influencia con sede asignada y distancia
        """
        municipios_con_area = []
        municipios_descartados = 0
        
        for municipio in municipios:
            if 'coordenadas' not in municipio:
                municipio['sede_mas_cercana'] = None
                municipio['distancia_km'] = None
                municipio['en_area_influencia'] = False
                municipios_con_area.append(municipio)
                continue
            
            distancia_minima = float('inf')
            sede_mas_cercana = None
            
            for sede in sedes:
                if 'coordenadas' in sede:
                    distancia = self.calculate_distance(
                        municipio['coordenadas'], 
                        sede['coordenadas']
                    )
                    
                    if distancia < distancia_minima:
                        distancia_minima = distancia
                        sede_mas_cercana = sede['nombre']
            
            municipio['sede_mas_cercana'] = sede_mas_cercana
            municipio['distancia_km'] = round(distancia_minima, 2)
            
            if radio_km is not None:
                if distancia_minima <= radio_km:
                    municipio['en_area_influencia'] = True
                    municipios_con_area.append(municipio)
                else:
                    municipios_descartados += 1
            else:
                municipio['en_area_influencia'] = True
                municipios_con_area.append(municipio)
        
        return municipios_con_area
