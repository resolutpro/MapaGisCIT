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
    page_title="CIT Mapper - Áreas de Influencia",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

def main():
    st.title("🗺️ CIT Mapper - Visualización de Áreas de Influencia")
    st.markdown("**Aplicación GIS para análisis territorial de Centros de Innovación Tecnológica**")
    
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
    def load_database_data():
        return db_manager.get_active_cit_data()
    
    # Inicializar estado de sesión con datos de BD
    if 'refresh_data' not in st.session_state:
        st.session_state.refresh_data = True
        
    if st.session_state.refresh_data:
        st.session_state.processed_data = load_database_data()
        st.session_state.refresh_data = False
        
    if 'current_map' not in st.session_state:
        st.session_state.current_map = None
    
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
    
    # Interfaz principal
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
                    
                    # Mostrar preview de datos
                    with st.expander("Vista previa de datos"):
                        st.write("**CIT Principal:**", excel_data['sede_info']['cit_principal'])
                        st.write("**Sedes encontradas:**")
                        for i, sede in enumerate(excel_data['sede_info']['sedes']):
                            st.write(f"  {i+1}. {sede['nombre']} ({sede['tipo']})")
                        st.write("**Municipios:**")
                        st.dataframe(pd.DataFrame(excel_data['municipios']))
                    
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
                                    
                                    # Calcular distancia a la sede más cercana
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
