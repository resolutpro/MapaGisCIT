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
        
        # Crear mapa base con optimizaciones de rendimiento (sin tiles por defecto)
        mapa = folium.Map(
            location=self.spain_center,
            zoom_start=self.default_zoom,
            tiles=None,  # No agregar tiles por defecto para control manual
            prefer_canvas=True,  # Mejora rendimiento con muchos elementos
            max_zoom=18,
            min_zoom=6
        )
        
        # SELECTOR DE MAPAS BASE (OSM / Satélite / Gris) - P0
        # 1. OpenStreetMap (por defecto)
        folium.TileLayer(
            tiles='OpenStreetMap',
            name='Calles (OSM)',
            overlay=False,
            control=True,
            show=True
        ).add_to(mapa)
        
        # 2. Vista Satélite
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='Satélite',
            overlay=False,
            control=True
        ).add_to(mapa)
        
        # 3. Mapa Gris (CartoDB Positron)
        folium.TileLayer(
            tiles='CartoDB positron',
            name='Gris (Minimalista)',
            overlay=False,
            control=True
        ).add_to(mapa)
        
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
        
        # Añadir control de capas con configuración optimizada
        folium.LayerControl(
            position='topright',
            collapsed=False
        ).add_to(mapa)
        
        # CONTROLES MEJORADOS (P0)
        
        # 1. Botón Fullscreen
        plugins.Fullscreen(
            position='topright',
            title='Pantalla completa',
            title_cancel='Salir de pantalla completa',
            force_separate_button=True
        ).add_to(mapa)
        
        # 2. Geocoder - Búsqueda de ubicaciones
        plugins.Geocoder(
            collapsed=True,
            position='topright',
            placeholder='Buscar municipio o CIT...',
            error_message='No encontrado'
        ).add_to(mapa)
        
        # 3. Localizarme - Ubicación del usuario
        plugins.LocateControl(
            position='topright',
            strings={
                'title': 'Ver mi ubicación',
                'popup': 'Estás aquí'
            }
        ).add_to(mapa)
        
        # 4. Minimapa
        minimap = plugins.MiniMap(
            tile_layer='OpenStreetMap',
            position='bottomleft',
            width=150,
            height=150,
            collapsed_width=25,
            collapsed_height=25,
            zoom_level_offset=-5,
            toggle_display=True
        )
        mapa.add_child(minimap)
        
        # 5. Medidor de distancias
        plugins.MeasureControl(
            position='bottomright',
            primary_length_unit='kilometers',
            secondary_length_unit='meters',
            primary_area_unit='hectares',
            secondary_area_unit='sqmeters'
        ).add_to(mapa)
        
        # 6. Control de dibujo (para buffers)
        plugins.Draw(
            export=True,
            filename='cit_shapes.geojson',
            position='topleft',
            draw_options={
                'polyline': True,
                'rectangle': True,
                'polygon': True,
                'circle': True,
                'marker': False,
                'circlemarker': False
            },
            edit_options={'edit': True}
        ).add_to(mapa)
        
        # Añadir plugin de clustering para municipios si hay muchos
        total_municipios = sum(len(cit['municipios']) for cit in cit_data_list)
        if total_municipios > 50:
            # Usar clustering para mejor rendimiento con muchos municipios
            cluster = plugins.MarkerCluster(
                name='Cluster Municipios',
                overlay=True,
                control=True,
                maxClusterRadius=30,
                spiderfyOnMaxZoom=True,  # Spiderfy para separar marcadores superpuestos
                showCoverageOnHover=True,
                zoomToBoundsOnClick=True
            )
            cluster.add_to(mapa)
        
        # Ajustar vista si hay datos
        if bounds:
            mapa.fit_bounds(bounds, padding=(20, 20))
        
        # Añadir leyenda
        self._add_legend(mapa)
        
        return mapa
    
    def _get_color_for_sede(self, index):
        """
        Retorna un color diferente para cada sede
        """
        colores_sedes = [
            '#FF6B6B',  # Rojo suave
            '#4ECDC4',  # Turquesa
            '#45B7D1',  # Azul
            '#96CEB4',  # Verde menta
            '#FFEAA7',  # Amarillo suave
            '#DDA0DD',  # Plum
            '#98D8C8'   # Menta
        ]
        return colores_sedes[index % len(colores_sedes)]
    
    def _crear_area_municipios_sede(self, municipios_coords, sede_coords, areas_group, nombre_sede, color):
        """
        Crea un área de influencia específica para una sede basada en sus municipios
        IMPORTANTE: Siempre incluye las coordenadas de la sede CIT en el área
        """
        try:
            # Intentar crear hull convexo si tenemos scipy
            import numpy as np
            from scipy.spatial import ConvexHull
            
            # CRUCIAL: Incluir las coordenadas de la sede en el cálculo del área
            all_coords = municipios_coords + [sede_coords]
            coords_array = np.array(all_coords)
            hull = ConvexHull(coords_array)
            hull_points = coords_array[hull.vertices].tolist()
            
            # Expandir ligeramente el polígono (10% hacia afuera para asegurar cobertura)
            centro = [np.mean([p[0] for p in hull_points]), np.mean([p[1] for p in hull_points])]
            hull_expandido = []
            for punto in hull_points:
                # Mover cada punto 10% más lejos del centro para garantizar que incluye todo
                dx = punto[0] - centro[0]
                dy = punto[1] - centro[1]
                nuevo_punto = [punto[0] + dx * 0.10, punto[1] + dy * 0.10]
                hull_expandido.append(nuevo_punto)
            
            folium.Polygon(
                locations=hull_expandido,
                popup=f"Área de influencia: {nombre_sede}<br>Municipios incluidos: {len(municipios_coords)}<br>🏢 Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.15,  # Menor opacidad para reducir superposición
                weight=3,  # Contorno más grueso
                opacity=0.9,  # Contorno más visible
                dashArray="5, 5",  # Líneas discontinuas para diferenciación
                smoothFactor=1.0
            ).add_to(areas_group)
            
        except ImportError:
            # Fallback: rectángulo que engloba todos los municipios + sede
            all_coords = municipios_coords + [sede_coords]
            lats = [coord[0] for coord in all_coords]
            lons = [coord[1] for coord in all_coords]
            
            # Expandir 10% en cada dirección para asegurar cobertura completa
            lat_margin = (max(lats) - min(lats)) * 0.10
            lon_margin = (max(lons) - min(lons)) * 0.10
            
            # Margen mínimo para evitar áreas demasiado pequeñas
            lat_margin = max(lat_margin, 0.01)  # ~1 km mínimo
            lon_margin = max(lon_margin, 0.01)  # ~1 km mínimo
            
            rectangulo = [
                [max(lats) + lat_margin, min(lons) - lon_margin],  # NW
                [max(lats) + lat_margin, max(lons) + lon_margin],  # NE
                [min(lats) - lat_margin, max(lons) + lon_margin],  # SE
                [min(lats) - lat_margin, min(lons) - lon_margin]   # SW
            ]
            
            folium.Polygon(
                locations=rectangulo,
                popup=f"Área aproximada: {nombre_sede}<br>Municipios: {len(municipios_coords)}<br>🏢 Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.12,  # Menor opacidad
                weight=3,  # Contorno más grueso
                opacity=0.8,  # Contorno más visible
                dashArray="8, 4",  # Líneas discontinuas diferentes
                smoothFactor=1.0
            ).add_to(areas_group)
    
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
                
                # Usar color específico para cada sede
                color_sede = self._get_color_for_sede(i)
                # Mapear colores hex a colores de iconos de Folium
                color_map = {
                    '#FF6B6B': 'red',      # Rojo suave
                    '#4ECDC4': 'blue',     # Turquesa -> azul
                    '#45B7D1': 'lightblue', # Azul
                    '#96CEB4': 'green',    # Verde menta
                    '#FFEAA7': 'orange',   # Amarillo suave -> naranja
                    '#DDA0DD': 'purple',   # Plum
                    '#98D8C8': 'lightgreen' # Menta
                }
                color = color_map.get(color_sede, 'red')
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
                
                # Crear área específica para cada sede con sus municipios asignados
                municipios_sede = [m for m in cit_data['municipios'] 
                                 if m.get('coordenadas') and m.get('en_area_influencia', True) 
                                 and m.get('sede_mas_cercana') == sede['nombre']]
                
                if municipios_sede:
                    municipios_coords = [m['coordenadas'] for m in municipios_sede]
                    
                    if len(municipios_coords) >= 3:
                        # Crear polígono específico para esta sede
                        color_sede = self._get_color_for_sede(i)
                        self._crear_area_municipios_sede(municipios_coords, sede_coords, areas_group, sede['nombre'], color_sede)
                    elif len(municipios_coords) > 0:
                        # Si hay pocos municipios, usar círculo pequeño
                        centro_mun = [
                            sum(coord[0] for coord in municipios_coords) / len(municipios_coords),
                            sum(coord[1] for coord in municipios_coords) / len(municipios_coords)
                        ]
                        radio_pequeno = min(15, radio_km * 0.3)
                        color_sede = self._get_color_for_sede(i)
                        
                        folium.Circle(
                            location=centro_mun,
                            radius=radio_pequeno * 1000,
                            popup=f"Área de {sede['nombre']}<br>Municipios: {len(municipios_sede)}<br>Radio: {radio_pequeno:.1f} km",
                            color=color_sede,
                            fillColor=color_sede,
                            fillOpacity=0.25,
                            weight=2,
                            opacity=0.8
                        ).add_to(areas_group)
        else:
            # Compatibilidad con formato anterior
            sede_coords = cit_data['coordenadas_sede']
            
            # Para formato anterior - crear área única ya que solo hay una sede
            municipios_coords = [m['coordenadas'] for m in cit_data['municipios'] 
                               if m.get('coordenadas') and m.get('en_area_influencia', True)]
            
            if len(municipios_coords) >= 3:
                # Crear polígono que envuelve todos los municipios (formato anterior)
                self._crear_area_municipios_sede(municipios_coords, sede_coords, areas_group, nombre_cit, self.colors['area_influencia'])
            elif municipios_coords:
                # Centro de los municipios existentes
                centro_mun = [
                    sum(coord[0] for coord in municipios_coords) / len(municipios_coords),
                    sum(coord[1] for coord in municipios_coords) / len(municipios_coords)
                ]
                radio_pequeno = min(15, radio_km * 0.3)
                centro_circulo = centro_mun
                radio_ajustado = radio_pequeno
            else:
                centro_circulo = sede_coords
                radio_ajustado = min(20, radio_km * 0.5)
            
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
            
            # Solo mostrar círculo si no se creó polígono
            if len(municipios_coords) < 3:
                folium.Circle(
                    location=centro_circulo,
                    radius=radio_ajustado * 1000,  # Convertir km a metros
                    popup=f"Área compacta: {radio_ajustado:.1f} km<br>Basada en ubicación de municipios",
                    color=self.colors['area_influencia'],
                    fillColor=self.colors['area_influencia'],
                    fillOpacity=0.2,
                weight=2,
                opacity=0.8
            ).add_to(areas_group)
        

        
        # Crear un diccionario para mapear sede a color - ASEGURAR CONSISTENCIA
        sede_colors = {}
        if 'sedes' in cit_data and cit_data['sedes']:
            for i, sede in enumerate(cit_data['sedes']):
                color_hex = self._get_color_for_sede(i)
                sede_colors[sede['nombre']] = color_hex
                # DEBUG: También añadir variaciones posibles del nombre
                nombre_limpio = sede['nombre'].strip().lower()
                sede_colors[nombre_limpio] = color_hex
        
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
                # Buscar el color de la sede correspondiente con múltiples intentos
                municipio_color = None
                
                # Intento 1: Coincidencia exacta
                if sede_info in sede_colors:
                    municipio_color = sede_colors[sede_info]
                
                # Intento 2: Coincidencia por nombre limpio
                elif sede_info.strip().lower() in sede_colors:
                    municipio_color = sede_colors[sede_info.strip().lower()]
                
                # Intento 3: Buscar parcialmente
                else:
                    for sede_nombre, color in sede_colors.items():
                        if (sede_info.lower() in sede_nombre.lower() or 
                            sede_nombre.lower() in sede_info.lower()):
                            municipio_color = color
                            break
                
                # Fallback si no se encuentra
                if not municipio_color:
                    municipio_color = '#27ae60'  # Verde por defecto
                    print(f"DEBUG: No se encontró color para sede '{sede_info}' del municipio '{municipio['nombre']}'")
                
                group = municipios_dentro_group
                municipios_dentro += 1
            else:
                # Municipios fuera de área en naranja
                municipio_color = '#f39c12'  # Naranja
                group = municipios_fuera_group
                municipios_fuera += 1
            
            # Usar CircleMarker para mejor rendimiento que Marker
            folium.CircleMarker(
                location=coords,
                radius=6,  # Ligeramente más grande para mejor visibilidad
                popup=folium.Popup(popup_municipio, max_width=300),
                tooltip=municipio['nombre'],
                color='white',
                fillColor=municipio_color,
                fillOpacity=0.85,
                weight=2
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
                    bottom: 50px; left: 50px; width: 270px; height: 180px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:13px; padding: 10px">
        <h4>🗺️ Leyenda</h4>
        <i style="color:#FF6B6B;">🏢</i> Sede 1 (roja) y sus municipios<br>
        <i style="color:#4ECDC4;">🏢</i> Sede 2 (azul) y sus municipios<br>
        <i style="color:#45B7D1;">🏢</i> Sede 3 (azul claro) y sus municipios<br>
        <i style="color:#96CEB4;">🏢</i> Sede 4 (verde) y sus municipios<br>
        <i style="color:#FFEAA7;">🏢</i> Sede 5 (naranja) y sus municipios<br>
        <i style="color:#f39c12;">●</i> Municipios fuera de área<br>
        <small>Cada sede tiene su color único que comparten sus municipios</small>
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
