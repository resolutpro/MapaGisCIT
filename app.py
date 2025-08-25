import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
import os
import json
import time
from datetime import datetime

# Importar módulos locales
from modules.excel_processor import ExcelProcessor
from modules.geocoding_service import GeocodingService
from modules.map_builder import MapBuilder
from modules.influence_calculator import InfluenceCalculator
from modules.cache_manager import CacheManager
from modules.database_manager import DatabaseManager

# Configuración de la página
st.set_page_config(
    page_title="Mapa CIT - Centros de Innovación Territorial",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="collapsed"
)

def main():
    # Header elegante
    st.markdown("""
    <div style="background: linear-gradient(90deg, #FF6B6B 0%, #4ECDC4 100%); 
                padding: 2rem; border-radius: 15px; margin-bottom: 2rem; text-align: center;
                box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
        <h1 style="color: white; margin: 0; font-size: 2.8rem; font-weight: 700; text-shadow: 2px 2px 4px rgba(0,0,0,0.3);">
            🏢 Mapa CIT
        </h1>
        <p style="color: white; margin: 0.5rem 0 0 0; font-size: 1.3rem; opacity: 0.95; font-weight: 300;">
            Centros de Innovación Territorial de España
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Inicializar servicios
    cache_manager = CacheManager()
    geocoding_service = GeocodingService(cache_manager)
    excel_processor = ExcelProcessor()
    influence_calculator = InfluenceCalculator()
    map_builder = MapBuilder()
    
    # Inicializar base de datos
    try:
        db_manager = DatabaseManager()
    except Exception as e:
        st.error(f"Error conectando a la base de datos: {str(e)}")
        st.stop()
    
    # Cargar datos desde la base de datos
    @st.cache_data(ttl=60)  # Cache por 1 minuto
    def load_database_data(force_refresh=False):
        return db_manager.get_active_cit_data()
    
    # Inicializar estado de sesión con datos de BD
    if 'refresh_data' not in st.session_state:
        st.session_state.refresh_data = True
        
    if st.session_state.refresh_data:
        # Limpiar caché cuando se fuerza el refresco
        load_database_data.clear()
        st.session_state.processed_data = load_database_data(force_refresh=True)
        st.session_state.refresh_data = False
        
    if 'current_map' not in st.session_state:
        st.session_state.current_map = None
        
    if 'show_admin' not in st.session_state:
        st.session_state.show_admin = False
    
    # Sidebar para configuración
    with st.sidebar:
        st.header("⚙️ Configuración")
        
        # Estadísticas de la base de datos
        st.subheader("📊 Estadísticas")
        try:
            db_stats = db_manager.get_database_stats()
            st.metric("CIT Activos", db_stats['cit_activos'])
            st.metric("Total Municipios", db_stats['total_municipios_activos'])
            st.metric("Total Sedes", db_stats['total_sedes_activas'])
            st.metric("Geocodificados", f"{db_stats['porcentaje_geocodificado']:.1f}%")
        except Exception as e:
            st.error(f"Error cargando estadísticas: {str(e)}")
        
        st.divider()
        
        # Botón para refrescar datos
        if st.button("🔄 Actualizar Mapa", help="Recargar datos desde la base de datos"):
            st.session_state.refresh_data = True
            st.rerun()
        
        # Gestión de datos históricos
        st.subheader("🗂️ Gestión de Datos")
        if st.button("📋 Ver Historial", help="Ver todos los CIT cargados"):
            with st.expander("Historial de CIT", expanded=True):
                try:
                    history = db_manager.get_cit_history()
                    if history:
                        df_history = pd.DataFrame(history)
                        st.dataframe(df_history[['nombre_cit', 'fecha_carga', 'activo', 'total_municipios']], 
                                   use_container_width=True)
                    else:
                        st.info("No hay datos en el historial")
                except Exception as e:
                    st.error(f"Error cargando historial: {str(e)}")
    
    # Comprobar si mostrar panel de administración
    if st.session_state.show_admin or not st.session_state.processed_data:
        show_admin_interface(db_manager, excel_processor, geocoding_service, influence_calculator, map_builder)
    else:
        # Vista principal para usuario final
        show_simplified_view(db_manager, map_builder)

def show_simplified_view(db_manager, map_builder):
    """Vista simplificada para usuario final"""
    
    # Estadísticas en cards elegantes
    col1, col2, col3, col4 = st.columns(4)
    
    try:
        db_stats = db_manager.get_database_stats()
        
        with col1:
            st.markdown("""
            <div style="background: white; padding: 1.5rem; border-radius: 10px; text-align: center; 
                        box-shadow: 0 2px 10px rgba(0,0,0,0.1); border-left: 4px solid #FF6B6B;">
                <h2 style="color: #FF6B6B; margin: 0; font-size: 2rem;">{}</h2>
                <p style="color: #666; margin: 0.5rem 0 0 0; font-weight: 500;">CIT Activos</p>
            </div>
            """.format(db_stats['cit_activos']), unsafe_allow_html=True)
        
        with col2:
            st.markdown("""
            <div style="background: white; padding: 1.5rem; border-radius: 10px; text-align: center; 
                        box-shadow: 0 2px 10px rgba(0,0,0,0.1); border-left: 4px solid #4ECDC4;">
                <h2 style="color: #4ECDC4; margin: 0; font-size: 2rem;">{}</h2>
                <p style="color: #666; margin: 0.5rem 0 0 0; font-weight: 500;">Sedes</p>
            </div>
            """.format(db_stats['total_sedes_activas']), unsafe_allow_html=True)
        
        with col3:
            st.markdown("""
            <div style="background: white; padding: 1.5rem; border-radius: 10px; text-align: center; 
                        box-shadow: 0 2px 10px rgba(0,0,0,0.1); border-left: 4px solid #45B7D1;">
                <h2 style="color: #45B7D1; margin: 0; font-size: 2rem;">{}</h2>
                <p style="color: #666; margin: 0.5rem 0 0 0; font-weight: 500;">Municipios</p>
            </div>
            """.format(db_stats['total_municipios_activos']), unsafe_allow_html=True)
        
        with col4:
            st.markdown("""
            <div style="background: white; padding: 1.5rem; border-radius: 10px; text-align: center; 
                        box-shadow: 0 2px 10px rgba(0,0,0,0.1); border-left: 4px solid #96CEB4;">
                <h2 style="color: #96CEB4; margin: 0; font-size: 2rem;">{:.1f}%</h2>
                <p style="color: #666; margin: 0.5rem 0 0 0; font-weight: 500;">Geocodificado</p>
            </div>
            """.format(db_stats['porcentaje_geocodificado']), unsafe_allow_html=True)
    except:
        pass
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    # Panel de control minimalista
    col_left, col_center, col_right = st.columns([1, 2, 1])
    
    with col_center:
        col_refresh, col_admin = st.columns(2)
        
        with col_refresh:
            if st.button("🔄 Actualizar Mapa", use_container_width=True, type="primary"):
                st.session_state.refresh_data = True
                st.rerun()
        
        with col_admin:
            if st.button("⚙️ Panel Administración", use_container_width=True):
                st.session_state.show_admin = True
                st.rerun()
    
    # Mapa principal
    st.markdown("""
    <div style="text-align: center; margin: 2rem 0 1rem 0;">
        <h2 style="color: #333; font-weight: 600;">Mapa Interactivo de Áreas de Influencia</h2>
        <p style="color: #666; font-size: 1.1rem;">Explora las sedes CIT y sus municipios asociados</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Generar y mostrar mapa
    with st.spinner("Cargando mapa..."):
        mapa = map_builder.create_map(st.session_state.processed_data)
        st.session_state.current_map = mapa
    
    # Mapa con diseño mejorado
    st.markdown("""
    <div style="border: 3px solid #f0f0f0; border-radius: 15px; padding: 10px; 
                background: white; box-shadow: 0 4px 20px rgba(0,0,0,0.1);">
    """, unsafe_allow_html=True)
    
    map_data = st_folium(
        mapa, 
        width=1400, 
        height=700,
        returned_objects=["bounds"],
        debug=False
    )
    
    st.markdown("</div>", unsafe_allow_html=True)
    
    # Información adicional compacta
    if st.session_state.processed_data:
        st.markdown("""
        <div style="margin-top: 2rem; background: #f8f9fa; padding: 1.5rem; border-radius: 10px;">
            <h3 style="color: #333; margin-bottom: 1rem;">💡 Información del Mapa</h3>
        </div>
        """, unsafe_allow_html=True)
        
        cols = st.columns(len(st.session_state.processed_data))
        
        for i, cit_data in enumerate(st.session_state.processed_data):
            nombre_cit = cit_data.get('nombre_cit', 'CIT Sin Nombre')
            municipios_en_area = len([m for m in cit_data['municipios'] if m.get('en_area_influencia', False)])
            num_sedes = len(cit_data.get('sedes', []))
            
            with cols[i]:
                st.markdown(f"""
                <div style="background: white; padding: 1rem; border-radius: 8px; text-align: center;">
                    <h4 style="color: #FF6B6B; margin-bottom: 0.5rem;">{nombre_cit}</h4>
                    <p style="margin: 0.2rem 0; color: #666;"><strong>{num_sedes}</strong> sedes</p>
                    <p style="margin: 0.2rem 0; color: #666;"><strong>{municipios_en_area}</strong> municipios</p>
                </div>
                """, unsafe_allow_html=True)

def show_admin_interface(db_manager, excel_processor, geocoding_service, influence_calculator, map_builder):
    """Interfaz completa para administración"""
    
    # Botón para volver a vista principal
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("🏠 Volver a Vista Principal", use_container_width=True, type="secondary"):
            st.session_state.show_admin = False
            st.rerun()
    
    # Mensaje informativo
    if not st.session_state.processed_data:
        st.markdown("""
        <div style="text-align: center; padding: 3rem; background: #f8f9fa; border-radius: 15px; margin: 2rem 0;">
            <h2 style="color: #666;">📋 Panel de Administración</h2>
            <p style="color: #888; font-size: 1.1rem; margin-bottom: 2rem;">
                No hay datos CIT cargados. Usa las herramientas administrativas para cargar información.
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="text-align: center; padding: 2rem; background: #e8f5e8; border-radius: 15px; margin: 2rem 0;">
            <h2 style="color: #2d5a2d;">⚙️ Panel de Administración</h2>
            <p style="color: #4a4a4a; font-size: 1.1rem;">
                Gestiona los datos CIT y la configuración de la aplicación.
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    # Interfaz de administración
    tab1, tab2, tab3, tab4 = st.tabs(["📁 Cargar Datos", "🗺️ Visualización", "📥 Exportar", "🗂️ Gestión BD"])
    
    with tab1:
        st.header("Cargar archivo Excel")
        st.markdown("""
        **La aplicación procesará:**
        - ✅ **Sedes CIT**: Detecta automáticamente sede principal y secundarias
        - ✅ **Municipios del área**: Geocodifica todos los municipios listados en el Excel
        - ✅ **Áreas de influencia**: Crea polígonos basados en los municipios incluidos
        - ✅ **Almacenamiento**: Guarda en base de datos para actualización progresiva del mapa
        
        **No necesitas preocuparte por criterios de radio o población** - la app usará exactamente los municipios que incluyas en tu Excel.
        """)
        
        uploaded_file = st.file_uploader(
            "Selecciona un archivo Excel",
            type=['xlsx', 'xls'],
            help="El archivo debe contener información de municipios y sede CIT"
        )
        
        if uploaded_file is not None:
            try:
                # Procesar archivo Excel
                with st.spinner("Procesando archivo Excel..."):
                    excel_data = excel_processor.process_file(uploaded_file)
                
                if excel_data:
                    st.success(f"✅ Archivo procesado correctamente. {len(excel_data['municipios'])} municipios encontrados.")
                    
                    # Mostrar preview de datos con información de debugging
                    with st.expander("Vista previa de datos"):
                        st.write("**CIT Principal:**", excel_data['sede_info']['cit_principal'])
                        st.write("**Sedes encontradas:**")
                        for i, sede in enumerate(excel_data['sede_info']['sedes']):
                            st.write(f"  {i+1}. {sede['nombre']} ({sede['tipo']})")
                        
                        # DEBUGGING: Mostrar información sobre las columnas detectadas
                        st.write("**🔍 DEBUG - Análisis de columnas del Excel:**")
                        # Obtener información de columnas identificadas del procesador
                        debug_info = excel_processor._identify_columns(pd.read_excel(uploaded_file).columns.str.lower().str.strip().tolist())
                        for campo, columna_detectada in debug_info.items():
                            if columna_detectada:
                                st.write(f"  ✅ {campo}: '{columna_detectada}'")
                            else:
                                st.write(f"  ❌ {campo}: NO DETECTADA")
                        
                        st.write("**Municipios:**")
                        df_municipios = pd.DataFrame(excel_data['municipios'])
                        st.dataframe(df_municipios)
                        
                        # DEBUGGING: Verificar si hay información de sede específica
                        municipios_con_sede = [m for m in excel_data['municipios'] if m.get('sede_especifica')]
                        if municipios_con_sede:
                            st.write(f"**🎯 MUNICIPIOS CON SEDE ESPECÍFICA DETECTADA ({len(municipios_con_sede)}):**")
                            for m in municipios_con_sede:
                                st.write(f"  • {m['nombre']} → Sede: '{m['sede_especifica']}'")
                        else:
                            st.warning("⚠️ No se detectó ninguna columna con asignación específica de sedes a municipios")
                            st.write("**Columnas disponibles en tu Excel:**")
                            cols = pd.read_excel(uploaded_file).columns.tolist()
                            for col in cols:
                                st.write(f"  • '{col}'")
                    
                    # Geocodificar datos
                    if st.button("🌍 Geocodificar y añadir al mapa", type="primary"):
                        with st.spinner("Geocodificando ubicaciones..."):
                            progress_bar = st.progress(0)
                            status_text = st.empty()
                            
                            # Geocodificar todas las sedes
                            sedes_geocodificadas = []
                            for i, sede in enumerate(excel_data['sede_info']['sedes']):
                                status_text.text(f"Geocodificando sede: {sede['nombre']}...")
                                coords = geocoding_service.geocode_location(sede['nombre'])
                                
                                if coords:
                                    sedes_geocodificadas.append({
                                        'nombre': sede['nombre'],
                                        'tipo': sede['tipo'],
                                        'coordenadas': coords
                                    })
                                    st.success(f"✅ Sede geocodificada: {sede['nombre']}")
                                else:
                                    st.warning(f"⚠️ No se pudo geocodificar: {sede['nombre']}")
                                
                                progress_bar.progress(0.2 * (i + 1) / len(excel_data['sede_info']['sedes']))
                            
                            if not sedes_geocodificadas:
                                st.error("❌ No se pudo geocodificar ninguna sede")
                                st.stop()
                            
                            # Usar la primera sede geocodificada como referencia principal
                            sede_principal = sedes_geocodificadas[0]
                            
                            # Geocodificar municipios
                            municipios_coords = []
                            total_municipios = len(excel_data['municipios'])
                            
                            for i, municipio in enumerate(excel_data['municipios']):
                                status_text.text(f"Geocodificando {municipio['nombre']}...")
                                coords = geocoding_service.geocode_location(f"{municipio['nombre']}, España")
                                
                                if coords:
                                    municipio_data = municipio.copy()
                                    municipio_data['coordenadas'] = coords
                                    
                                    # PRIORIZAR la sede específica del Excel si está disponible
                                    sede_especifica_excel = municipio.get('sede_especifica')
                                    
                                    if sede_especifica_excel:
                                        # Buscar la sede específica mencionada en el Excel
                                        sede_encontrada = None
                                        sede_mas_cercana = None
                                        distance = None
                                        
                                        for sede_geo in sedes_geocodificadas:
                                            # Buscar coincidencia exacta o parcial con la sede del Excel
                                            if (sede_especifica_excel.lower() in sede_geo['nombre'].lower() or 
                                                sede_geo['nombre'].lower() in sede_especifica_excel.lower()):
                                                sede_encontrada = sede_geo
                                                distance = influence_calculator.calculate_distance(
                                                    sede_geo['coordenadas'], coords
                                                )
                                                sede_mas_cercana = sede_geo['nombre']
                                                break
                                        
                                        # Si no se encontró coincidencia exacta, usar la primera sede disponible
                                        if not sede_encontrada:
                                            st.warning(f"⚠️ No se encontró la sede '{sede_especifica_excel}' para {municipio['nombre']}. Usando sede por defecto.")
                                            sede_encontrada = sedes_geocodificadas[0]
                                            distance = influence_calculator.calculate_distance(
                                                sede_encontrada['coordenadas'], coords
                                            )
                                            sede_mas_cercana = sede_encontrada['nombre']
                                    else:
                                        # Fallback: Calcular distancia a la sede más cercana (comportamiento anterior)
                                        distancias_sedes = []
                                        for sede_geo in sedes_geocodificadas:
                                            dist = influence_calculator.calculate_distance(
                                                sede_geo['coordenadas'], coords
                                            )
                                            distancias_sedes.append({
                                                'sede': sede_geo['nombre'],
                                                'distancia': dist
                                            })
                                        
                                        # Usar la distancia mínima a cualquier sede
                                        distancia_minima = min(distancias_sedes, key=lambda x: x['distancia'])
                                        distance = distancia_minima['distancia']
                                        sede_mas_cercana = distancia_minima['sede']
                                    
                                    # IMPORTANTE: Todos los municipios en el Excel están en área de influencia
                                    # No aplicamos criterios automáticos - el usuario ya los ha seleccionado
                                    municipio_data['en_area_influencia'] = True  # Siempre True
                                    municipio_data['distancia_km'] = round(distance, 2)
                                    municipio_data['sede_mas_cercana'] = sede_mas_cercana
                                    
                                    municipios_coords.append(municipio_data)
                                else:
                                    st.warning(f"⚠️ No se pudo geocodificar: {municipio['nombre']}")
                                
                                progress_bar.progress(0.2 + 0.8 * (i + 1) / total_municipios)
                                time.sleep(0.1)  # Respetar límites de API
                            
                            # Guardar en base de datos
                            try:
                                cit_id = db_manager.save_cit_data(
                                    nombre_cit=excel_data['sede_info']['cit_principal'],
                                    archivo_original=uploaded_file.name,
                                    sedes_data=sedes_geocodificadas,
                                    municipios_data=municipios_coords,
                                    radio_influencia=30.0  # Valor fijo, no se usa para criterios
                                )
                                
                                st.success(f"✅ Datos guardados en base de datos (ID: {cit_id})")
                                
                                # Refrescar datos de la sesión
                                st.session_state.refresh_data = True
                                
                            except Exception as e:
                                st.error(f"❌ Error guardando en base de datos: {str(e)}")
                                # Mantener el comportamiento anterior como fallback
                                processed_cit = {
                                    'nombre_cit': excel_data['sede_info']['cit_principal'],
                                    'sedes': sedes_geocodificadas,
                                    'coordenadas_sede': sede_principal['coordenadas'],
                                    'municipios': municipios_coords,
                                    'radio_influencia': 30.0,
                                    'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                }
                                st.session_state.processed_data.append(processed_cit)
                            
                            status_text.text("✅ Geocodificación completada")
                            progress_bar.progress(1.0)
                            
                            st.success(f"🎉 CIT '{excel_data['sede_info']['cit_principal']}' con {len(sedes_geocodificadas)} sedes añadido correctamente al mapa")
                            time.sleep(1)
                            st.rerun()
                
            except Exception as e:
                st.error(f"❌ Error procesando archivo: {str(e)}")
    
    with tab2:
        st.header("Mapa Interactivo")
        
        if st.session_state.processed_data:
            # Generar mapa con optimizaciones
            with st.spinner("Generando mapa optimizado..."):
                mapa = map_builder.create_map(st.session_state.processed_data)
                st.session_state.current_map = mapa
            
            # Mostrar mapa con configuración optimizada
            map_data = st_folium(
                mapa, 
                width=1200, 
                height=600,
                returned_objects=["bounds"],  # Reducir datos retornados
                debug=False  # Desactivar debug para mejor rendimiento
            )
            
            # Información detallada
            st.subheader("📋 Información Detallada")
            
            for i, cit_data in enumerate(st.session_state.processed_data):
                nombre_cit = cit_data.get('nombre_cit', cit_data.get('nombre_sede', 'CIT Sin Nombre'))
                with st.expander(f"CIT: {nombre_cit} (Cargado: {cit_data['timestamp']})"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        if 'sedes' in cit_data:
                            st.write(f"**Sedes ({len(cit_data['sedes'])}):**")
                            for sede in cit_data['sedes']:
                                st.write(f"  • {sede['nombre']} ({sede['tipo']})")
                        else:
                            st.write(f"**Coordenadas sede:** {cit_data['coordenadas_sede']}")
                        st.write(f"**Radio influencia:** {cit_data['radio_influencia']} km")
                        
                        municipios_en_area = [m for m in cit_data['municipios'] if m.get('en_area_influencia', False)]
                        municipios_fuera_area = [m for m in cit_data['municipios'] if not m.get('en_area_influencia', False)]
                        
                        st.metric("Municipios en área", len(municipios_en_area))
                        st.metric("Municipios fuera área", len(municipios_fuera_area))
                    
                    with col2:
                        # Tabla de municipios
                        df_municipios = pd.DataFrame(cit_data['municipios'])
                        if not df_municipios.empty:
                            columns_to_show = ['nombre', 'poblacion', 'distancia_km', 'en_area_influencia']
                            if 'sede_mas_cercana' in df_municipios.columns:
                                columns_to_show.append('sede_mas_cercana')
                            
                            df_display = df_municipios[columns_to_show].copy()
                            column_names = ['Municipio', 'Población', 'Distancia (km)', 'En Área']
                            if len(columns_to_show) > 4:
                                column_names.append('Sede Más Cercana')
                            
                            df_display.columns = column_names
                            st.dataframe(df_display, use_container_width=True)
        else:
            st.info("📝 No hay datos cargados. Por favor, sube un archivo Excel en la pestaña 'Cargar Datos'.")
    
    with tab3:
        st.header("Exportar Mapa")
        
        if st.session_state.current_map:
            col1, col2 = st.columns(2)
            
            with col1:
                filename = st.text_input(
                    "Nombre del archivo",
                    value=f"mapa_cit_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                    help="Nombre del archivo HTML a generar"
                )
            
            with col2:
                if st.button("📥 Exportar Mapa HTML", type="primary"):
                    try:
                        # Crear directorio exports si no existe
                        os.makedirs("exports", exist_ok=True)
                        
                        # Generar archivo
                        export_path = f"exports/{filename}.html"
                        st.session_state.current_map.save(export_path)
                        
                        st.success(f"✅ Mapa exportado como: {export_path}")
                        
                        # Ofrecer descarga
                        with open(export_path, 'r', encoding='utf-8') as f:
                            html_content = f.read()
                        
                        st.download_button(
                            label="⬇️ Descargar archivo HTML",
                            data=html_content,
                            file_name=f"{filename}.html",
                            mime="text/html"
                        )
                        
                    except Exception as e:
                        st.error(f"❌ Error exportando mapa: {str(e)}")
            
            # Mostrar archivos exportados
            if os.path.exists("exports"):
                exported_files = [f for f in os.listdir("exports") if f.endswith('.html')]
                if exported_files:
                    st.subheader("📁 Archivos Exportados")
                    for file in exported_files:
                        st.write(f"- {file}")
        else:
            st.info("📝 No hay mapa para exportar. Primero carga datos y visualiza el mapa.")
    
    with tab4:
        st.header("🗂️ Gestión de Base de Datos")
        
        # Estadísticas detalladas
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📊 Estadísticas Detalladas")
            try:
                detailed_stats = db_manager.get_database_stats()
                st.json(detailed_stats)
            except Exception as e:
                st.error(f"Error cargando estadísticas: {str(e)}")
        
        with col2:
            st.subheader("🔧 Acciones")
            
            if st.button("🔄 Refrescar todo", help="Recargar todos los datos"):
                st.session_state.refresh_data = True
                st.rerun()
            
            st.divider()
            
            # Eliminar CIT completo
            st.subheader("🗑️ Eliminar Excel/CIT")
            try:
                cit_names = db_manager.get_cit_names()
                if cit_names:
                    selected_cit = st.selectbox(
                        "Seleccionar CIT para eliminar:",
                        options=[""] + cit_names,
                        help="Eliminará TODOS los datos de este CIT de la base de datos"
                    )
                    
                    if selected_cit:
                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button(f"🗑️ Eliminar {selected_cit}", 
                                       type="secondary",
                                       help="¡CUIDADO! Esta acción no se puede deshacer"):
                                try:
                                    deleted_count = db_manager.delete_cit_by_name(selected_cit)
                                    st.success(f"✅ Eliminados {deleted_count} registros de {selected_cit}")
                                    st.session_state.refresh_data = True
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error eliminando: {str(e)}")
                else:
                    st.info("No hay CIT para eliminar")
            except Exception as e:
                st.error(f"Error cargando lista CIT: {str(e)}")
            
            st.divider()
            
            # Historial completo
            st.subheader("📋 Historial Completo")
            try:
                history = db_manager.get_cit_history()
                if history:
                    df_history = pd.DataFrame(history)
                    
                    # Mostrar tabla
                    st.dataframe(
                        df_history[['id', 'nombre_cit', 'fecha_carga', 'activo', 'total_municipios', 'total_sedes']],
                        use_container_width=True
                    )
                else:
                    st.info("No hay datos en el historial")
            except Exception as e:
                st.error(f"Error cargando historial: {str(e)}")

if __name__ == "__main__":
    main()
