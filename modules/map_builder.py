import folium
from folium import plugins
import numpy as np
from typing import List, Dict, Tuple
import streamlit as st
from .influence_calculator import InfluenceCalculator
from .influence_calculator import InfluenceCalculator

class MapBuilder:
    """
    Constructor de mapas interactivos usando Folium
    """
    
    def __init__(self):
        # Coordenadas del centro de España
        self.spain_center = [40.4168, -3.7038]
        self.default_zoom = 6
        
        # Inicializar calculadora de influencia
        self.influence_calculator = InfluenceCalculator()
        
        # Colores para diferentes elementos
        self.colors = {
            'sede_cit': '#e74c3c',  # Rojo para sedes CIT
            'municipio_dentro': '#27ae60',  # Verde para municipios en área
            'municipio_fuera': '#f39c12',  # Naranja para municipios fuera
            'area_influencia': '#3498db'  # Azul para área de influencia
        }
    
    def create_map(self, cit_data_list: List[Dict]) -> folium.Map:
        """
        Crea un mapa con todas las áreas de influencia de los CIT
        
        Args:
            cit_data_list: Lista de datos de CIT procesados
            
        Returns:
            Mapa de Folium con todas las capas
        """
        # Calcular bounds para centrar el mapa
        bounds = self._calculate_bounds(cit_data_list)
        
        # Crear mapa base
        mapa = folium.Map(
            location=self.spain_center,
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # Añadir controles de capas
        sede_group = folium.FeatureGroup(name="Sedes CIT")
        areas_group = folium.FeatureGroup(name="Áreas de Influencia")
        municipios_dentro_group = folium.FeatureGroup(name="Municipios en Área")
        municipios_fuera_group = folium.FeatureGroup(name="Municipios fuera de Área")
        
        # Procesar cada CIT
        for i, cit_data in enumerate(cit_data_list):
            self._add_cit_to_map(
                mapa, cit_data, i,
                sede_group, areas_group,
                municipios_dentro_group, municipios_fuera_group
            )
        
        # Añadir grupos al mapa
        sede_group.add_to(mapa)
        areas_group.add_to(mapa)
        municipios_dentro_group.add_to(mapa)
        municipios_fuera_group.add_to(mapa)
        
        # Añadir control de capas
        folium.LayerControl().add_to(mapa)
        
        # Ajustar vista si hay datos
        if bounds:
            mapa.fit_bounds(bounds, padding=(20, 20))
        
        # Añadir leyenda
        self._add_legend(mapa)
        
        return mapa
    
    def _add_cit_to_map(self, mapa: folium.Map, cit_data: Dict, index: int,
                       sede_group: folium.FeatureGroup,
                       areas_group: folium.FeatureGroup,
                       municipios_dentro_group: folium.FeatureGroup,
                       municipios_fuera_group: folium.FeatureGroup):
        """
        Añade un CIT específico al mapa con todos sus elementos
        """
        radio_km = cit_data['radio_influencia']
        nombre_cit = cit_data.get('nombre_cit', cit_data.get('nombre_sede', 'CIT'))
        
        # Añadir marcadores para todas las sedes
        if 'sedes' in cit_data and cit_data['sedes']:
            for i, sede in enumerate(cit_data['sedes']):
                sede_coords = sede['coordenadas']
                
                popup_sede = f"""
                <b>🏢 {sede['nombre']}</b><br>
                <b>CIT:</b> {nombre_cit}<br>
                <b>Tipo:</b> {sede['tipo']}<br>
                <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
                <b>Radio influencia:</b> {radio_km} km<br>
                <b>Municipios totales:</b> {len(cit_data['municipios'])}<br>
                <b>Cargado:</b> {cit_data['timestamp']}
                """
                
                # Color diferente para sede principal vs secundarias
                color = 'red' if sede['tipo'] == 'principal' else 'darkred'
                icon = 'building' if sede['tipo'] == 'principal' else 'home'
                
                folium.Marker(
                    location=sede_coords,
                    popup=folium.Popup(popup_sede, max_width=300),
                    tooltip=f"{sede['tipo'].title()}: {sede['nombre']}",
                    icon=folium.Icon(
                        color=color,
                        icon=icon,
                        prefix='fa'
                    )
                ).add_to(sede_group)
                
                # Calcular radio inteligente basado en la distribución de municipios
                municipios_coords = [m['coordenadas'] for m in cit_data['municipios'] 
                                   if m.get('coordenadas') and m.get('en_area_influencia', True)]
                
                if municipios_coords:
                    # Calcular el centro geográfico de los municipios
                    centro_municipios = [
                        sum(coord[0] for coord in municipios_coords) / len(municipios_coords),
                        sum(coord[1] for coord in municipios_coords) / len(municipios_coords)
                    ]
                    
                    # Encontrar la distancia máxima desde el centro geográfico de municipios
                    max_dist_centro = 0
                    for coord in municipios_coords:
                        dist = self.influence_calculator.calculate_distance(centro_municipios, coord)
                        max_dist_centro = max(max_dist_centro, dist)
                    
                    # Usar el radio que mejor cubra el área real, con 15% de margen
                    radio_por_municipios = max_dist_centro * 1.15
                    radio_ajustado = max(radio_km * 0.8, radio_por_municipios)  # Reducir el radio base
                else:
                    radio_ajustado = radio_km
                
                # Círculo de área de influencia (solo para la primera sede o sede principal)
                if i == 0 or sede['tipo'] == 'principal':
                    folium.Circle(
                        location=sede_coords,
                        radius=radio_ajustado * 1000,  # Convertir km a metros
                        popup=f"Área de influencia: {radio_ajustado:.1f} km - {sede['nombre']}<br>Radio optimizado basado en municipios incluidos",
                        color=self.colors['area_influencia'],
                        fillColor=self.colors['area_influencia'],
                        fillOpacity=0.1,
                        weight=2,
                        opacity=0.8
                    ).add_to(areas_group)
        else:
            # Compatibilidad con formato anterior
            sede_coords = cit_data['coordenadas_sede']
            
            # Calcular radio inteligente también para formato anterior
            municipios_coords = [m['coordenadas'] for m in cit_data['municipios'] 
                               if m.get('coordenadas') and m.get('en_area_influencia', True)]
            
            if municipios_coords:
                # Calcular centro geográfico de municipios
                centro_municipios = [
                    sum(coord[0] for coord in municipios_coords) / len(municipios_coords),
                    sum(coord[1] for coord in municipios_coords) / len(municipios_coords)
                ]
                
                # Distancia máxima desde el centro de municipios
                max_dist_centro = 0
                for coord in municipios_coords:
                    dist = self.influence_calculator.calculate_distance(centro_municipios, coord)
                    max_dist_centro = max(max_dist_centro, dist)
                
                radio_por_municipios = max_dist_centro * 1.15
                radio_ajustado = max(radio_km * 0.8, radio_por_municipios)
                
                # Ajustar la posición del círculo al centro de municipios si está muy lejos de la sede
                dist_sede_centro = self.influence_calculator.calculate_distance(sede_coords, centro_municipios)
                if dist_sede_centro > radio_km * 0.5:  # Si el centro está lejos de la sede
                    # Usar el centro de municipios como centro del círculo
                    centro_circulo = centro_municipios
                else:
                    centro_circulo = sede_coords
            else:
                radio_ajustado = radio_km
                centro_circulo = sede_coords
            
            popup_sede = f"""
            <b>🏢 {nombre_cit}</b><br>
            <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
            <b>Radio influencia:</b> {radio_ajustado:.1f} km (ajustado)<br>
            <b>Municipios totales:</b> {len(cit_data['municipios'])}<br>
            <b>Cargado:</b> {cit_data['timestamp']}
            """
            
            folium.Marker(
                location=sede_coords,
                popup=folium.Popup(popup_sede, max_width=300),
                tooltip=f"CIT: {nombre_cit}",
                icon=folium.Icon(
                    color='red',
                    icon='building',
                    prefix='fa'
                )
            ).add_to(sede_group)
            
            # Círculo de área de influencia optimizado
            folium.Circle(
                location=centro_circulo,
                radius=radio_ajustado * 1000,  # Convertir km a metros
                popup=f"Área de influencia: {radio_ajustado:.1f} km<br>Centro optimizado basado en distribución de municipios",
                color=self.colors['area_influencia'],
                fillColor=self.colors['area_influencia'],
                fillOpacity=0.1,
                weight=2,
                opacity=0.8
            ).add_to(areas_group)
        

        
        # Marcadores para municipios
        municipios_dentro = 0
        municipios_fuera = 0
        
        for municipio in cit_data['municipios']:
            if 'coordenadas' not in municipio:
                continue
                
            coords = municipio['coordenadas']
            en_area = municipio.get('en_area_influencia', False)
            
            # Información del popup
            sede_info = municipio.get('sede_mas_cercana', nombre_cit)
            popup_municipio = f"""
            <b>🏘️ {municipio['nombre']}</b><br>
            <b>Población:</b> {municipio.get('poblacion', 'N/A'):,}<br>
            <b>Distancia:</b> {municipio.get('distancia_km', 'N/A')} km<br>
            <b>Tiempo viaje:</b> {municipio.get('tiempo_viaje', 'N/A')} min<br>
            <b>En área influencia:</b> {'✅ Sí' if en_area else '❌ No'}<br>
            <b>CIT:</b> {nombre_cit}<br>
            <b>Sede más cercana:</b> {sede_info}
            """
            
            if en_area:
                color = 'green'
                icon = 'check'
                group = municipios_dentro_group
                municipios_dentro += 1
            else:
                color = 'orange'
                icon = 'times'
                group = municipios_fuera_group
                municipios_fuera += 1
            
            folium.Marker(
                location=coords,
                popup=folium.Popup(popup_municipio, max_width=300),
                tooltip=municipio['nombre'],
                icon=folium.Icon(
                    color=color,
                    icon=icon,
                    prefix='fa'
                )
            ).add_to(group)
    
    def _calculate_bounds(self, cit_data_list: List[Dict]) -> List[List[float]]:
        """
        Calcula los bounds del mapa para centrar la vista
        """
        if not cit_data_list:
            return []
        
        all_coords = []
        
        for cit_data in cit_data_list:
            # Añadir coordenadas de sede
            all_coords.append(cit_data['coordenadas_sede'])
            
            # Añadir coordenadas de municipios
            for municipio in cit_data['municipios']:
                if 'coordenadas' in municipio:
                    all_coords.append(municipio['coordenadas'])
        
        if not all_coords:
            return []
        
        # Calcular bounds
        lats = [coord[0] for coord in all_coords]
        lons = [coord[1] for coord in all_coords]
        
        return [
            [min(lats), min(lons)],
            [max(lats), max(lons)]
        ]
    
    def _add_legend(self, mapa: folium.Map):
        """
        Añade una leyenda al mapa
        """
        legend_html = '''
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 180px; height: 140px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 10px">
        <h4>Leyenda</h4>
        <i style="color:#e74c3c;">●</i> Sedes CIT<br>
        <i style="color:#3498db;">●</i> Área de influencia<br>
        <i style="color:#27ae60;">●</i> Municipios en área<br>
        <i style="color:#f39c12;">●</i> Municipios fuera área<br>
        </div>
        '''
        mapa.get_root().add_child(folium.Element(legend_html))
    
    def export_to_html(self, mapa: folium.Map, filename: str) -> str:
        """
        Exporta el mapa a un archivo HTML
        
        Args:
            mapa: Mapa de Folium a exportar
            filename: Nombre del archivo de destino
            
        Returns:
            Ruta del archivo generado
        """
        full_path = f"exports/{filename}"
        mapa.save(full_path)
        return full_path
