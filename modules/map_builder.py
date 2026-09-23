import folium
import re
import math
from html import escape
from folium import plugins
import numpy as np
from typing import List, Dict, Tuple
from .influence_calculator import InfluenceCalculator


def _haversine_km(lat1, lon1, lat2, lon2):
    """Distancia en km entre dos coordenadas usando la fórmula de Haversine."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _circulo_envolvente(puntos):
    """
    Devuelve (centro [lat, lon], radio_km) del círculo mínimo que cubre todos los puntos.
    Centro = centroide geográfico; radio = distancia máxima al punto más alejado + 10% margen.
    """
    lat_c = sum(p[0] for p in puntos) / len(puntos)
    lon_c = sum(p[1] for p in puntos) / len(puntos)
    radio = max(_haversine_km(lat_c, lon_c, p[0], p[1]) for p in puntos)
    radio = max(radio * 1.10, 3.0)  # margen 10%, mínimo 3 km
    return [lat_c, lon_c], radio


_SPANISH_LOWER = {
    "de",
    "del",
    "la",
    "las",
    "el",
    "los",
    "y",
    "e",
    "en",
    "da",
    "do",
    "dos",
    "i",
}


def _safe_html(value) -> str:
    """Codifica cualquier dato procedente de Excel antes de insertarlo en HTML."""
    return escape(str(value if value is not None else ""), quote=True)


def format_cit_name(name) -> str:
    if not name:
        return ""
    s = re.sub(
        r"^\s*c[\.\-]?\s*i[\.\-]?\s*t[\.\-]?\s*", "", str(name), flags=re.IGNORECASE
    ).strip()
    if not s:
        return "CIT"
    out = []
    for i, w in enumerate(s.lower().split()):
        if i > 0 and w in _SPANISH_LOWER:
            out.append(w)
        else:
            out.append("-".join(p[:1].upper() + p[1:] for p in w.split("-")))
    return "CIT " + " ".join(out)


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
            "sede_cit": "#e74c3c",  # Rojo para sedes CIT
            "municipio_dentro": "#27ae60",  # Verde para municipios en área
            "municipio_fuera": "#f39c12",  # Naranja para municipios fuera
            "area_influencia": "#3498db",  # Azul para área de influencia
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
            tiles="OpenStreetMap",
            prefer_canvas=True,  # Mejora rendimiento con muchos elementos
            max_zoom=18,
            min_zoom=6,
        )

        # Las sedes se agrupan por proximidad para mantener legible la vista nacional.
        # Al acercar el mapa, cada grupo se separa automáticamente en sus marcadores.
        cluster_convenio = """
        function(cluster) {
          return L.divIcon({
            html: '<div><span>' + cluster.getChildCount() + '</span></div>',
            className: 'marker-cluster cit-cluster cit-cluster-convenio',
            iconSize: new L.Point(42, 42)
          });
        }
        """
        cluster_protocolo = """
        function(cluster) {
          return L.divIcon({
            html: '<div><span>' + cluster.getChildCount() + '</span></div>',
            className: 'marker-cluster cit-cluster cit-cluster-protocolo',
            iconSize: new L.Point(42, 42)
          });
        }
        """
        sede_convenio_group = plugins.MarkerCluster(
            name="Centros · Convenio",
            overlay=True,
            control=True,
            show=True,
            icon_create_function=cluster_convenio,
            options={"maxClusterRadius": 55, "showCoverageOnHover": False},
        )
        areas_convenio_group = folium.FeatureGroup(name="Áreas · Convenio")
        sede_protocolo_group = plugins.MarkerCluster(
            name="Centros · Protocolo",
            overlay=True,
            control=True,
            show=True,
            icon_create_function=cluster_protocolo,
            options={"maxClusterRadius": 55, "showCoverageOnHover": False},
        )
        areas_protocolo_group = folium.FeatureGroup(name="Áreas · Protocolo")
        municipios_dentro_group = folium.FeatureGroup(
            name="Municipios · Cubiertos", show=True
        )
        municipios_fuera_group = folium.FeatureGroup(
            name="Municipios · Fuera del área", show=False
        )

        # Procesar cada CIT
        for i, cit_data in enumerate(cit_data_list):
            tipo = (cit_data.get("tipo_acuerdo") or "convenio").lower()
            if tipo == "protocolo":
                sede_group = sede_protocolo_group
                areas_group = areas_protocolo_group
            else:
                sede_group = sede_convenio_group
                areas_group = areas_convenio_group
            self._add_cit_to_map(
                mapa,
                cit_data,
                i,
                sede_group,
                areas_group,
                municipios_dentro_group,
                municipios_fuera_group,
                tipo_acuerdo=tipo,
            )

        # Añadir grupos al mapa
        sede_convenio_group.add_to(mapa)
        areas_convenio_group.add_to(mapa)
        sede_protocolo_group.add_to(mapa)
        areas_protocolo_group.add_to(mapa)
        municipios_dentro_group.add_to(mapa)
        municipios_fuera_group.add_to(mapa)

        # Añadir control de capas con configuración optimizada
        folium.LayerControl(position="topright", collapsed=True).add_to(mapa)

        # Ajustar vista si hay datos
        if bounds:
            mapa.fit_bounds(bounds, padding=(20, 20))

        # Añadir leyenda
        self._add_legend(mapa)

        # Ajustes visuales del mapa y de sus controles nativos.
        mapa.get_root().header.add_child(
            folium.Element("""
        <style>
          html, body { background:#EAF0F5; }
          .leaflet-control-zoom, .leaflet-control-layers {
            border:0 !important; border-radius:11px !important;
            box-shadow:0 7px 24px rgba(15,39,68,.18) !important;
            overflow:hidden;
          }
          .leaflet-control-zoom a { color:#17324D !important; border-color:#E2E8F0 !important; }
          .leaflet-control-layers-toggle { width:44px !important; height:44px !important; background-size:20px 20px; }
          .leaflet-control-layers-expanded {
            min-width:228px; padding:12px 14px; color:#263B50;
            font:600 12px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
          }
          .leaflet-control-layers-base, .leaflet-control-layers-separator { display:none; }
          .leaflet-control-layers-overlays label { margin:5px 0; }
          .leaflet-control-layers-overlays input { accent-color:#1769E0; }
          .leaflet-popup-content-wrapper { border-radius:12px; box-shadow:0 12px 34px rgba(15,39,68,.2); }
          .leaflet-popup-content { color:#2B3E50; font:13px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; }
          .cit-cluster { background:rgba(23,105,224,.18); border-radius:50%; }
          .cit-cluster > div {
            display:flex; align-items:center; justify-content:center;
            width:32px; height:32px; margin:5px; border-radius:50%;
            background:#1769E0; color:#fff; font:800 12px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
            box-shadow:0 3px 10px rgba(23,105,224,.35);
          }
          .cit-cluster-protocolo { background:rgba(45,62,80,.18); }
          .cit-cluster-protocolo > div { background:#2D3E50; box-shadow:0 3px 10px rgba(45,62,80,.3); }
          .leaflet-tooltip { border:0; border-radius:7px; color:#17324D; box-shadow:0 4px 14px rgba(15,39,68,.14); }
          @media (max-width:600px) {
            .leaflet-control-layers-expanded { min-width:200px; max-width:calc(100vw - 32px); }
          }
        </style>
        """)
        )

        return mapa

    def _get_color_for_sede(self, index, tipo_acuerdo="convenio"):
        """
        Retorna un color diferente para cada sede - colores muy diferenciados.
        Los protocolos usan una paleta gris/neutra para distinguirse claramente
        de los convenios (que son coloridos).
        """
        if (tipo_acuerdo or "convenio").lower() == "protocolo":
            colores_protocolo = [
                "#374151",  # Gris pizarra oscuro
                "#1F2937",  # Casi negro
                "#4B5563",  # Gris medio
                "#6B7280",  # Gris claro
                "#111827",  # Negro azulado
            ]
            return colores_protocolo[index % len(colores_protocolo)]

        colores_sedes = [
            "#FF0000",  # Rojo brillante
            "#0066FF",  # Azul intenso
            "#00CC00",  # Verde brillante
            "#FF6600",  # Naranja
            "#9900FF",  # Morado
            "#FFCC00",  # Amarillo dorado
            "#00CCCC",  # Cyan
            "#FF0099",  # Magenta
            "#006633",  # Verde oscuro
            "#CC0000",  # Rojo oscuro
        ]
        return colores_sedes[index % len(colores_sedes)]

    def _crear_area_municipios_sede(
        self,
        municipios_coords,
        sede_coords,
        areas_group,
        nombre_sede,
        color,
        tipo_acuerdo="convenio",
    ):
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
            centro = [
                np.mean([p[0] for p in hull_points]),
                np.mean([p[1] for p in hull_points]),
            ]
            hull_expandido = []
            for punto in hull_points:
                # Mover cada punto 10% más lejos del centro para garantizar que incluye todo
                dx = punto[0] - centro[0]
                dy = punto[1] - centro[1]
                nuevo_punto = [punto[0] + dx * 0.10, punto[1] + dy * 0.10]
                hull_expandido.append(nuevo_punto)

            es_protocolo = (tipo_acuerdo or "convenio").lower() == "protocolo"
            nombre_sede_html = _safe_html(nombre_sede)
            folium.Polygon(
                locations=hull_expandido,
                popup=f"Área de influencia: {nombre_sede_html}<br>Tipo: {'Protocolo' if es_protocolo else 'Convenio'}<br>Municipios incluidos: {len(municipios_coords)}<br>Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.0 if es_protocolo else 0.15,
                weight=3 if es_protocolo else 3,
                opacity=0.95,
                dashArray="2, 6" if es_protocolo else "5, 5",
                smoothFactor=1.0,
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
                [min(lats) - lat_margin, min(lons) - lon_margin],  # SW
            ]

            es_protocolo = (tipo_acuerdo or "convenio").lower() == "protocolo"
            nombre_sede_html = _safe_html(nombre_sede)
            folium.Polygon(
                locations=rectangulo,
                popup=f"Área aproximada: {nombre_sede_html}<br>Tipo: {'Protocolo' if es_protocolo else 'Convenio'}<br>Municipios: {len(municipios_coords)}<br>Sede CIT incluida",
                color=color,
                fillColor=color,
                fillOpacity=0.0 if es_protocolo else 0.12,
                weight=3,
                opacity=0.9,
                dashArray="2, 6" if es_protocolo else "8, 4",
                smoothFactor=1.0,
            ).add_to(areas_group)

    def _add_cit_to_map(
        self,
        mapa: folium.Map,
        cit_data: Dict,
        index: int,
        sede_group: folium.FeatureGroup,
        areas_group: folium.FeatureGroup,
        municipios_dentro_group: folium.FeatureGroup,
        municipios_fuera_group: folium.FeatureGroup,
        tipo_acuerdo: str = "convenio",
    ):
        """
        Añade un CIT específico al mapa con todos sus elementos
        """
        radio_km = cit_data["radio_influencia"]
        nombre_cit_raw = cit_data.get("nombre_cit", cit_data.get("nombre_sede", "CIT"))
        nombre_cit = format_cit_name(nombre_cit_raw)
        nombre_cit_html = _safe_html(nombre_cit)
        es_protocolo = (tipo_acuerdo or "convenio").lower() == "protocolo"
        tipo_label = "Protocolo" if es_protocolo else "Convenio"

        # Añadir marcadores para todas las sedes
        if "sedes" in cit_data and cit_data["sedes"]:
            for i, sede in enumerate(cit_data["sedes"]):
                sede_coords = sede["coordenadas"]
                sede_nombre_html = _safe_html(sede.get("nombre", ""))
                sede_tipo_html = _safe_html(sede.get("tipo", ""))

                popup_sede = f"""
                <b>{sede_nombre_html}</b><br>
                <b>CIT:</b> {nombre_cit_html}<br>
                <b>Acuerdo:</b> {tipo_label}<br>
                <b>Tipo sede:</b> {sede_tipo_html}<br>
                <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
                <b>Radio influencia:</b> {radio_km} km<br>
                <b>Municipios totales:</b> {len(cit_data["municipios"])}
                """

                # Usar color específico para cada sede
                color_sede = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)
                # Mapear colores hex a colores de iconos de Folium
                color_map = {
                    "#FF0000": "red",  # Rojo brillante
                    "#0066FF": "blue",  # Azul intenso
                    "#00CC00": "green",  # Verde brillante
                    "#FF6600": "orange",  # Naranja
                    "#9900FF": "purple",  # Morado
                    "#FFCC00": "orange",  # Amarillo dorado -> naranja
                    "#00CCCC": "lightblue",  # Cyan
                    "#FF0099": "pink",  # Magenta -> rosa
                    "#006633": "darkgreen",  # Verde oscuro
                    "#CC0000": "red",  # Rojo oscuro
                    "#374151": "gray",
                    "#1F2937": "black",
                    "#4B5563": "gray",
                    "#6B7280": "lightgray",
                    "#111827": "black",
                }
                color = color_map.get(color_sede, "red")
                icon = "building" if sede["tipo"] == "principal" else "home"
                tooltip_txt = f"[{tipo_label}] {_safe_html(str(sede.get('tipo', '')).title())}: {sede_nombre_html}"

                # Mismo pin para convenios y protocolos.
                # Diferenciación por color: convenios = colores vivos,
                # protocolos = gris/negro (mantiene coherencia visual).
                folium.Marker(
                    location=sede_coords,
                    popup=folium.Popup(popup_sede, max_width=300),
                    tooltip=tooltip_txt,
                    icon=folium.Icon(color=color, icon=icon, prefix="fa"),
                ).add_to(sede_group)

                # Crear área específica para cada sede con sus municipios asignados
                municipios_sede = [
                    m
                    for m in cit_data["municipios"]
                    if m.get("coordenadas")
                    and m.get("en_area_influencia", True)
                    and m.get("sede_mas_cercana") == sede["nombre"]
                ]

                if municipios_sede:
                    municipios_coords = [m["coordenadas"] for m in municipios_sede]

                    if len(municipios_coords) >= 3:
                        # Crear polígono específico para esta sede
                        color_sede = self._get_color_for_sede(
                            i, tipo_acuerdo=tipo_acuerdo
                        )
                        self._crear_area_municipios_sede(
                            municipios_coords,
                            sede_coords,
                            areas_group,
                            sede["nombre"],
                            color_sede,
                            tipo_acuerdo=tipo_acuerdo,
                        )
                    elif len(municipios_coords) > 0:
                        # Círculo que cubre la sede + todos sus municipios
                        todos_puntos = [sede_coords] + municipios_coords
                        centro, radio_calculado = _circulo_envolvente(todos_puntos)
                        color_sede = self._get_color_for_sede(
                            i, tipo_acuerdo=tipo_acuerdo
                        )

                        folium.Circle(
                            location=centro,
                            radius=radio_calculado * 1000,
                            popup=f"Área de {sede_nombre_html}<br>Tipo: {tipo_label}<br>Municipios: {len(municipios_sede)}<br>Radio: {radio_calculado:.1f} km",
                            color=color_sede,
                            fillColor=color_sede,
                            fillOpacity=0.0 if es_protocolo else 0.25,
                            weight=3 if es_protocolo else 2,
                            opacity=0.9,
                            dashArray="2, 6" if es_protocolo else None,
                        ).add_to(areas_group)
        else:
            # Compatibilidad con formato anterior
            sede_coords = cit_data["coordenadas_sede"]

            # Inicializar variables para evitar errores
            centro_circulo = sede_coords
            radio_ajustado = min(20, radio_km * 0.5)

            # Para formato anterior - crear área única ya que solo hay una sede
            municipios_coords = [
                m["coordenadas"]
                for m in cit_data["municipios"]
                if m.get("coordenadas") and m.get("en_area_influencia", True)
            ]

            if len(municipios_coords) >= 3:
                # Crear polígono que envuelve todos los municipios (formato anterior)
                self._crear_area_municipios_sede(
                    municipios_coords,
                    sede_coords,
                    areas_group,
                    nombre_cit,
                    self.colors["area_influencia"],
                    tipo_acuerdo=tipo_acuerdo,
                )
            elif municipios_coords:
                # Centro de los municipios existentes
                centro_mun = [
                    sum(coord[0] for coord in municipios_coords)
                    / len(municipios_coords),
                    sum(coord[1] for coord in municipios_coords)
                    / len(municipios_coords),
                ]
                radio_pequeno = min(15, radio_km * 0.3)
                centro_circulo = centro_mun
                radio_ajustado = radio_pequeno

            popup_sede = f"""
            <b>{nombre_cit_html}</b><br>
            <b>Coordenadas:</b> {sede_coords[0]:.4f}, {sede_coords[1]:.4f}<br>
            <b>Radio influencia:</b> {radio_ajustado:.1f} km (ajustado)<br>
            <b>Municipios totales:</b> {len(cit_data["municipios"])}
            """

            folium.Marker(
                location=sede_coords,
                popup=folium.Popup(popup_sede, max_width=300),
                tooltip=f"CIT: {nombre_cit_html}",
                icon=folium.Icon(color="red", icon="building", prefix="fa"),
            ).add_to(sede_group)

            # Solo mostrar círculo si no se creó polígono
            if len(municipios_coords) < 3:
                folium.Circle(
                    location=centro_circulo,
                    radius=radio_ajustado * 1000,  # Convertir km a metros
                    popup=f"Área compacta: {radio_ajustado:.1f} km<br>Basada en ubicación de municipios",
                    color=self.colors["area_influencia"],
                    fillColor=self.colors["area_influencia"],
                    fillOpacity=0.2,
                    weight=2,
                    opacity=0.8,
                ).add_to(areas_group)

        # Crear un diccionario para mapear sede a color - ASEGURAR CONSISTENCIA
        sede_colors = {}
        if "sedes" in cit_data and cit_data["sedes"]:
            for i, sede in enumerate(cit_data["sedes"]):
                color_hex = self._get_color_for_sede(i, tipo_acuerdo=tipo_acuerdo)
                sede_colors[sede["nombre"]] = color_hex
                # DEBUG: También añadir variaciones posibles del nombre
                nombre_limpio = sede["nombre"].strip().lower()
                sede_colors[nombre_limpio] = color_hex

        # Marcadores para municipios
        municipios_dentro = 0
        municipios_fuera = 0

        for municipio in cit_data["municipios"]:
            if "coordenadas" not in municipio:
                continue

            coords = municipio["coordenadas"]
            en_area = municipio.get("en_area_influencia", False)

            # Información del popup
            sede_info = str(municipio.get("sede_mas_cercana", nombre_cit) or "")
            _pob = municipio.get("poblacion", 0)
            try:
                _pob_num = int(float(_pob or 0))
            except (TypeError, ValueError):
                _pob_num = 0
            _pob_str = f"{_pob_num:,}" if _pob_num > 0 else "Sin datos"
            popup_municipio = f"""
            <b>{_safe_html(municipio.get("nombre", ""))}</b><br>
            <b>Población:</b> {_safe_html(_pob_str)}<br>
            <b>Distancia:</b> {_safe_html(municipio.get("distancia_km", "N/A"))} km<br>
            <b>Tiempo viaje:</b> {_safe_html(municipio.get("tiempo_viaje", "N/A"))} min<br>
            <b>En área influencia:</b> {"Si" if en_area else "No"}<br>
            <b>CIT:</b> {nombre_cit_html}<br>
            <b>Sede más cercana:</b> {_safe_html(sede_info)}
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
                        if (
                            sede_info.lower() in sede_nombre.lower()
                            or sede_nombre.lower() in sede_info.lower()
                        ):
                            municipio_color = color
                            break

                # Fallback si no se encuentra
                if not municipio_color:
                    municipio_color = "#27ae60"  # Verde por defecto

                group = municipios_dentro_group
                municipios_dentro += 1
            else:
                # Municipios fuera de área en naranja
                municipio_color = "#f39c12"  # Naranja
                group = municipios_fuera_group
                municipios_fuera += 1

            # Usar CircleMarker para mejor rendimiento que Marker
            folium.CircleMarker(
                location=coords,
                radius=4,
                popup=folium.Popup(popup_municipio, max_width=300),
                tooltip=_safe_html(municipio.get("nombre", "")),
                color="white",
                fillColor=municipio_color,
                fillOpacity=0.75,
                weight=1,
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
            all_coords.append(cit_data["coordenadas_sede"])

            # Añadir coordenadas de municipios
            for municipio in cit_data["municipios"]:
                if "coordenadas" in municipio:
                    all_coords.append(municipio["coordenadas"])

        if not all_coords:
            return []

        # Calcular bounds
        lats = [coord[0] for coord in all_coords]
        lons = [coord[1] for coord in all_coords]

        return [[min(lats), min(lons)], [max(lats), max(lons)]]

    def _add_legend(self, mapa: folium.Map):
        """
        Añade una leyenda al mapa (sin emoji)
        """
        legend_html = """
        <div style="position:fixed;bottom:24px;left:14px;z-index:9999;
                    background:rgba(255,255,255,.94);border:1px solid #dce3ea;border-radius:10px;
                    padding:9px 12px;font:600 11px/1.35 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
                    box-shadow:0 6px 20px rgba(15,39,68,.14);backdrop-filter:blur(8px);">
          <div style="display:flex;align-items:center;gap:7px;color:#33495f;">
            <span style="width:9px;height:9px;border-radius:50%;background:#1769e0;"></span> Convenio
            <span style="width:9px;height:9px;border-radius:50%;background:#374151;margin-left:5px;"></span> Protocolo
          </div>
          <div style="margin-top:5px;color:#718096;font-weight:500;">Municipios ocultos inicialmente · Abrir capas</div>
        </div>
        """
        mapa.get_root().add_child(folium.Element(legend_html))
