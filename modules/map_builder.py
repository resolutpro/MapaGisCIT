import folium
import re
import math
from folium import plugins
import numpy as np
from typing import List, Dict, Tuple
import streamlit as st
from .influence_calculator import InfluenceCalculator


def _haversine_km(lat1, lon1, lat2, lon2):
    """Distancia en km entre dos coordenadas usando la fórmula de Haversine."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _circulo_envolvente(puntos):
    """
    Devuelve (centro [lat, lon], radio_km) del círculo mínimo que cubre todos los puntos.
    Centro = centroide geográfico; radio = distancia máxima al punto más alejado + 10% margen.
    """
    lat_c = sum(p[0] for p in puntos) / len(puntos)
    lon_c = sum(p[1] for p in puntos) / len(puntos)
    radio = max(_haversine_km(lat_c, lon_c, p[0], p[1]) for p in puntos)
    radio = max(radio * 1.10, 3.0)   # margen 10%, mínimo 3 km
    return [lat_c, lon_c], radio

_SPANISH_LOWER = {'de','del','la','las','el','los','y','e','en','da','do','dos','i'}

def format_cit_name(name) -> str:
    if not name:
        return ''
    s = re.sub(r'^\s*c[\.\-]?\s*i[\.\-]?\s*t[\.\-]?\s*', '', str(name), flags=re.IGNORECASE).strip()
    if not s:
        return 'CIT'
    out = []
    for i, w in enumerate(s.lower().split()):
        if i > 0 and w in _SPANISH_LOWER:
            out.append(w)
        else:
            out.append('-'.join(p[:1].upper() + p[1:] for p in w.split('-')))
    return 'CIT ' + ' '.join(out)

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
        
        # Crear mapa base con optimizaciones de rendimiento
        mapa = folium.Map(
            location=self.spain_center,
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap',
            prefer_canvas=True,  # Mejora rendimiento con muchos elementos
            max_zoom=18,
            min_zoom=6
        )
        
        # Añadir controles de capas (separados por tipo de acuerdo)
        sede_convenio_group = folium.FeatureGroup(name="CIT Convenio - Sedes")
        areas_convenio_group = folium.FeatureGroup(name="CIT Convenio - Áreas")
        sede_protocolo_group = folium.FeatureGroup(name="CIT Protocolo - Sedes")
        areas_protocolo_group = folium.FeatureGroup(name="CIT Protocolo - Áreas")
        municipios_dentro_group = folium.FeatureGroup(name="Municipios en Área")
        municipios_fuera_group = folium.FeatureGroup(name="Municipios fuera de Área", show=False)
        
        # Procesar cada CIT
        for i, cit_data in enumerate(cit_data_list):
            tipo = (cit_data.get('tipo_acuerdo') or 'convenio').lower()
            if tipo == 'protocolo':
                sede_group = sede_protocolo_group
                areas_group = areas_protocolo_group
            else:
                sede_group = sede_convenio_group
                areas_group = areas_convenio_group
            self._add_cit_to_map(
                mapa, cit_data, i,
                sede_group, areas_group,
                municipios_dentro_group, municipios_fuera_group,
                tipo_acuerdo=tipo
            )
        
        # Añadir grupos al mapa
        sede_convenio_group.add_to(mapa)
        areas_convenio_group.add_to(mapa)
        sede_protocolo_group.add_to(mapa)
        areas_protocolo_group.add_to(mapa)
        municipios_dentro_group.add_to(mapa)
        municipios_fuera_group.add_to(mapa)
        
        # Añadir control de capas con configuración optimizada
        folium.LayerControl(
            position='topright',
            collapsed=False
        ).add_to(mapa)
        
        # Ajustar vista si hay datos
        if bounds:
            mapa.fit_bounds(bounds, padding=(20, 20))
        
        # Añadir leyenda
        self._add_legend(mapa)
        
        return mapa
    
    def _get_color_for_sede(self, index, tipo_acuerdo='convenio'):
        """
        Retorna un color diferente para cada sede - colores muy diferenciados.
        Los protocolos usan una paleta gris/neutra para distinguirse claramente
        de los convenios (que son coloridos).
        """
        if (tipo_acuerdo or 'convenio').lower() == 'protocolo':
            colores_protocolo = [
                '#374151',  # Gris pizarra oscuro
                '#1F2937',  # Casi negro
                '#4B5563',  # Gris medio
                '#6B7280',  # Gris claro
                '#111827',  # Negro azulado
            ]
            return colores_protocolo[index % len(colores_protocolo)]
        
        colores_sedes = [
            '#FF0000',  # Rojo brillante
            '#0066FF',  # Azul intenso
            '#00CC00',  # Verde brillante
            '#FF6600',  # Naranja
            '#9900FF',  # Morado
            '#FFCC00',  # Amarillo dorado
            '#00CCCC',  # Cyan
            '#FF0099',  # Magenta
            '#006633',  # Verde oscuro
            '#CC0000'   # Rojo oscuro
        ]
        return colores_sedes[index % len(colores_sedes)]
    
    def _crear_area_municipios_sede(self, municipios_coords, sede_coords, areas_group, nombre_sede, color, tipo_acuerdo='convenio'):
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
            
            es_protocolo = (tipo_acuerdo or 'convenio').lower() == 'protocolo'
            folium.Polygon(
                locations=hull_expandido,
                popup=f"Área de influencia: {nombre_sede}<br>Tipo: {'Protocolo' if es_protocolo else 'Convenio'}<br>Municipios incluidos: {len(municipios_coords)}<br>Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.0 if es_protocolo else 0.15,
                weight=3 if es_protocolo else 3,
                opacity=0.95,
                dashArray="2, 6" if es_protocolo else "5, 5",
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
            
            es_protocolo = (tipo_acuerdo or 'convenio').lower() == 'protocolo'
            folium.Polygon(
                locations=rectangulo,
                popup=f"Área aproximada: {nombre_sede}<br>Tipo: {'Protocolo' if es_protocolo else 'Convenio'}<br>Municipios: {len(municipios_coords)}<br>Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.0 if es_protocolo else 0.12,
                weight=3,
                opacity=0.9,
                dashArray="2, 6" if es_protocolo else "8, 4",
                smoothFactor=1.0
            ).add_to(areas_group)
    
    def _add_cit_to_map(self, mapa: folium.Map, cit_data: Dict, index: int,
                       sede_group: folium.FeatureGroup,
                       areas_group: folium.FeatureGroup,
                       municipios_dentro_group: folium.FeatureGroup,
                       municipios_fuera_group: folium.FeatureGroup,
                       tipo_acuerdo: str = 'convenio'):
        """
        Añade un CIT específico al mapa con todos sus elementos
        """
        radio_km = cit_data['radio_influencia']
        nombre_cit_raw = cit_data.get('nombre_cit', cit_data.get('nombre_sede', 'CIT'))
        nombre_cit = format_cit_name(nombre_cit_raw)
        es_protocolo = (tipo_acuerdo or 'convenio').lower() == 'protocolo'
        tipo_label = 'Protocolo' if es_protocolo else 'Convenio'
        
        # Añadir marcadores para todas las sedes
        if 'sedes' in cit_data and cit_data['sedes']:
            for i, sede in enumerate(cit_data['sedes']):
                sede_coords = sede['coordenadas']
                
                popup_sede = f"""
                <b>{sede['nombre']}</b><br>
                <b>CIT:</b> {nombre_cit}<br>
                <b>Acuerdo:</b> {tipo_label}<br>
                <b>Tipo sede:</b> {sede['tipo']}<br>
                <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
                <b>Radio influencia:</b> {radio_km} km<br>
                <b>Municipios totales:</b> {len(cit_data['municipios'])}
                """
                
                # Usar color específico para cada sede
                color_sede = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)
                # Mapear colores hex a colores de iconos de Folium
                color_map = {
                    '#FF0000': 'red',         # Rojo brillante
                    '#0066FF': 'blue',        # Azul intenso
                    '#00CC00': 'green',       # Verde brillante
                    '#FF6600': 'orange',      # Naranja
                    '#9900FF': 'purple',      # Morado
                    '#FFCC00': 'orange',      # Amarillo dorado -> naranja
                    '#00CCCC': 'lightblue',   # Cyan
                    '#FF0099': 'pink',        # Magenta -> rosa
                    '#006633': 'darkgreen',   # Verde oscuro
                    '#CC0000': 'red',         # Rojo oscuro
                    '#374151': 'gray',
                    '#1F2937': 'black',
                    '#4B5563': 'gray',
                    '#6B7280': 'lightgray',
                    '#111827': 'black',
                }
                color = color_map.get(color_sede, 'red')
                icon = 'building' if sede['tipo'] == 'principal' else 'home'
                tooltip_txt = f"[{tipo_label}] {sede['tipo'].title()}: {sede['nombre']}"
                
                # Mismo pin para convenios y protocolos.
                # Diferenciación por color: convenios = colores vivos,
                # protocolos = gris/negro (mantiene coherencia visual).
                folium.Marker(
                    location=sede_coords,
                    popup=folium.Popup(popup_sede, max_width=300),
                    tooltip=tooltip_txt,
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
                        color_sede = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)
                        self._crear_area_municipios_sede(municipios_coords, sede_coords, areas_group, sede['nombre'], color_sede, tipo_acuerdo=tipo_acuerdo)
                    elif len(municipios_coords) > 0:
                        # Círculo que cubre la sede + todos sus municipios
                        todos_puntos = [sede_coords] + municipios_coords
                        centro, radio_calculado = _circulo_envolvente(todos_puntos)
                        color_sede = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)

                        folium.Circle(
                            location=centro,
                            radius=radio_calculado * 1000,
                            popup=f"Área de {sede['nombre']}<br>Tipo: {tipo_label}<br>Municipios: {len(municipios_sede)}<br>Radio: {radio_calculado:.1f} km",
                            color=color_sede,
                            fillColor=color_sede,
                            fillOpacity=0.0 if es_protocolo else 0.25,
                            weight=3 if es_protocolo else 2,
                            opacity=0.9,
                            dashArray="2, 6" if es_protocolo else None
                        ).add_to(areas_group)
        else:
            # Compatibilidad con formato anterior
            sede_coords = cit_data['coordenadas_sede']
            
            # Inicializar variables para evitar errores
            centro_circulo = sede_coords
            radio_ajustado = min(20, radio_km * 0.5)
            
            # Para formato anterior - crear área única ya que solo hay una sede
            municipios_coords = [m['coordenadas'] for m in cit_data['municipios'] 
                               if m.get('coordenadas') and m.get('en_area_influencia', True)]
            
            if len(municipios_coords) >= 3:
                # Crear polígono que envuelve todos los municipios (formato anterior)
                self._crear_area_municipios_sede(municipios_coords, sede_coords, areas_group, nombre_cit, self.colors['area_influencia'], tipo_acuerdo=tipo_acuerdo)
            elif municipios_coords:
                # Centro de los municipios existentes
                centro_mun = [
                    sum(coord[0] for coord in municipios_coords) / len(municipios_coords),
                    sum(coord[1] for coord in municipios_coords) / len(municipios_coords)
                ]
                radio_pequeno = min(15, radio_km * 0.3)
                centro_circulo = centro_mun
                radio_ajustado = radio_pequeno
            
            popup_sede = f"""
            <b>{nombre_cit}</b><br>
            <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
            <b>Radio influencia:</b> {radio_ajustado:.1f} km (ajustado)<br>
            <b>Municipios totales:</b> {len(cit_data['municipios'])}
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
                color_hex = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)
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
            _pob = municipio.get('poblacion', 0)
            _pob_str = f"{_pob:,}" if _pob and _pob > 0 else "Sin datos"
            popup_municipio = f"""
            <b>{municipio['nombre']}</b><br>
            <b>Población:</b> {_pob_str}<br>
            <b>Distancia:</b> {municipio.get('distancia_km', 'N/A')} km<br>
            <b>Tiempo viaje:</b> {municipio.get('tiempo_viaje', 'N/A')} min<br>
            <b>En área influencia:</b> {'Si' if en_area else 'No'}<br>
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
                radius=4,
                popup=folium.Popup(popup_municipio, max_width=300),
                tooltip=municipio['nombre'],
                color='white',
                fillColor=municipio_color,
                fillOpacity=0.75,
                weight=1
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
        Añade una leyenda al mapa (sin emoji)
        """
        legend_html = '''
        <div style="position:fixed;bottom:28px;left:14px;z-index:9999;
                    background:#fff;border:1px solid #d1d5db;border-radius:10px;
                    padding:12px 16px;font-size:12px;font-family:sans-serif;
                    box-shadow:0 2px 10px rgba(0,0,0,.12);min-width:210px;max-width:240px;">
          <div style="font-weight:700;color:#0F2744;margin-bottom:10px;font-size:13px;
                      border-bottom:1px solid #f0f0f0;padding-bottom:7px;">Leyenda</div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:13px;height:13px;background:#e74c3c;border-radius:3px;flex-shrink:0;"></div>
            <span style="color:#374151;">Sede CIT principal</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:13px;height:13px;background:#0066FF;border-radius:3px;flex-shrink:0;"></div>
            <span style="color:#374151;">Sede CIT secundaria</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:11px;height:11px;background:#27ae60;border-radius:50%;border:2px solid white;
                        box-shadow:0 0 0 1px #27ae60;flex-shrink:0;margin-left:1px;"></div>
            <span style="color:#374151;">Municipio en área</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
            <div style="width:11px;height:11px;background:#f39c12;border-radius:50%;border:2px solid white;
                        box-shadow:0 0 0 1px #f39c12;flex-shrink:0;margin-left:1px;"></div>
            <span style="color:#374151;">Municipio fuera de área</span>
          </div>
          <div style="margin-top:9px;padding-top:7px;border-top:1px solid #f0f0f0;
                      font-weight:700;color:#0F2744;font-size:11.5px;margin-bottom:6px;">
            Tipo de acuerdo
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:22px;height:10px;border:2px solid #0066FF;border-radius:2px;
                        background:rgba(0,102,255,.18);flex-shrink:0;"></div>
            <span style="color:#374151;">Convenio (color + relleno)</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:22px;height:10px;border:2px dashed #374151;border-radius:2px;
                        background:transparent;flex-shrink:0;"></div>
            <span style="color:#374151;">Protocolo (gris, solo borde)</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <div style="width:14px;height:14px;border-radius:50%;background:#0066FF;flex-shrink:0;"></div>
            <span style="color:#374151;">Sede convenio (color vivo)</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <div style="width:14px;height:14px;border-radius:50%;background:#374151;flex-shrink:0;"></div>
            <span style="color:#374151;">Sede protocolo (gris/negro)</span>
          </div>
          <div style="margin-top:9px;padding-top:7px;border-top:1px solid #f0f0f0;
                      color:#9CA3AF;font-size:10.5px;">
            Cada sede tiene su color propio.<br>
            Use el control (esquina sup. derecha) para<br>mostrar u ocultar capas.
          </div>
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
