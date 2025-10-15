
import streamlit as st
import pandas as pd
import time
from datetime import datetime
from pathlib import Path

# Configuración de la página
st.set_page_config(
    page_title="CIT Mapper - Centros de Innovación Territorial",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Cargar CSS externo
def load_css():
    css_file = Path("static/styles.css")
    if css_file.exists():
        with open(css_file) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    
    # CSS adicional inline para integraciones Streamlit
    st.markdown("""
    <style>
        /* Ocultar elementos Streamlit por defecto */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header {visibility: hidden;}
        
        /* Ajustar padding del contenedor principal */
        .main .block-container {
            padding-top: 1rem;
            padding-bottom: 2rem;
            max-width: 100%;
        }
        
        /* Botones Streamlit con nuevo estilo */
        .stButton > button {
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.2s;
        }
        
        .stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }
        
        /* Selectbox y inputs */
        .stSelectbox, .stTextInput, .stDateInput {
            font-size: 14px;
        }
        
        /* Tabs modernos */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 8px 16px;
        }
        
        /* Métricas de Streamlit con diseño personalizado */
        [data-testid="stMetricValue"] {
            font-size: 32px;
            font-weight: 700;
        }
        
        [data-testid="stMetricLabel"] {
            font-size: 13px;
            color: #6B7280;
            font-weight: 500;
        }
        
        /* Skeleton loading */
        .skeleton {
            background: linear-gradient(90deg, #E5E7EB 25%, #F3F4F6 50%, #E5E7EB 75%);
            background-size: 200% 100%;
            animation: skeleton-loading 1.5s ease-in-out infinite;
            border-radius: 8px;
        }
        
        @keyframes skeleton-loading {
            0% { background-position: 200% 0; }
            100% { background-position: -200% 0; }
        }
        transition: all 0.2s !important;
    }
    
    .btn-primary:hover {
        background: #1D4ED8 !important;
        transform: translateY(-1px);
    }
    
    .btn-secondary {
        background: #F3F4F6 !important;
        color: #374151 !important;
        padding: 0.75rem 2rem !important;
        border-radius: 8px !important;
        border: 1px solid #D1D5DB !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        min-height: 44px !important;
    }
    
    /* Skeleton loading */
    .skeleton {
        background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
        background-size: 200% 100%;
        animation: loading 1.5s infinite;
        border-radius: 4px;
        height: 20px;
    }
    
    @keyframes loading {
        0% { background-position: 200% 0; }
        100% { background-position: -200% 0; }
    }
    
    /* Ocultar elementos de Streamlit */
    .stAlert > div { margin-top: 1rem; }
    .stSpinner > div { text-align: center; }
    
    /* Responsive */
    @media (max-width: 768px) {
        .nav-menu { flex-direction: column; gap: 1rem; }
        .cta-buttons { flex-direction: column; align-items: center; }
        .kpi-container { flex-direction: column; }
        .hero-title { font-size: 2rem; }
    }
</style>
""", unsafe_allow_html=True)

def init_session_state():
    """Inicializar estado de sesión"""
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 'home'
    if 'admin_authenticated' not in st.session_state:
        st.session_state.admin_authenticated = False
    if 'admin_session_time' not in st.session_state:
        st.session_state.admin_session_time = None
    if 'admin_attempts' not in st.session_state:
        st.session_state.admin_attempts = 0
    if 'processed_data' not in st.session_state:
        st.session_state.processed_data = []

def render_navigation():
    """Renderizar navegación superior"""
    pages = {
        'home': '🏠 Inicio',
        'mapa': '🗺️ Mapa',
        'exportar': '📥 Exportar',
        'ayuda': '❓ Ayuda',
        'admin': '⚙️ Admin'
    }
    
    st.markdown('<div class="nav-container">', unsafe_allow_html=True)
    cols = st.columns(len(pages))
    
    for i, (page_key, page_label) in enumerate(pages.items()):
        with cols[i]:
            if st.button(page_label, key=f"nav_{page_key}", use_container_width=True):
                st.session_state.current_page = page_key
                st.rerun()
    
    st.markdown('</div>', unsafe_allow_html=True)

def check_admin_session():
    """Verificar sesión de administrador"""
    if st.session_state.admin_authenticated and st.session_state.admin_session_time:
        # Sesión de 24 horas
        elapsed = time.time() - st.session_state.admin_session_time
        if elapsed > 24 * 3600:  # 24 horas
            st.session_state.admin_authenticated = False
            st.session_state.admin_session_time = None
            return False
    return st.session_state.admin_authenticated

def render_filters_sidebar():
    """Sidebar con filtros para el mapa - P0"""
    from modules.database_manager import DatabaseManager
    from datetime import datetime, timedelta
    
    db_manager = DatabaseManager()
    
    with st.sidebar:
        st.markdown("### 🔍 Filtros")
        st.markdown("---")
        
        # Filtro por CIT
        cit_names = db_manager.get_cit_names()
        selected_cits = st.multiselect(
            "📍 Seleccionar CIT",
            options=cit_names,
            default=None,
            help="Filtrar por Centros de Innovación específicos"
        )
        
        # Filtro por provincia
        provincias = db_manager.get_provincias_from_cit()
        selected_provincias = st.multiselect(
            "🗺️ Provincia/Comunidad",
            options=provincias,
            default=None,
            help="Filtrar por provincia o comunidad autónoma"
        )
        
        # Filtro por estado
        estado = st.selectbox(
            "⚡ Estado",
            options=['Todos', 'Activo', 'Inactivo'],
            index=0,
            help="Filtrar por estado de activación"
        )
        
        # Filtro por fecha
        st.markdown("📅 **Rango de Fechas**")
        col1, col2 = st.columns(2)
        with col1:
            fecha_desde = st.date_input(
                "Desde",
                value=None,
                help="Fecha mínima de carga"
            )
        with col2:
            fecha_hasta = st.date_input(
                "Hasta",
                value=None,
                help="Fecha máxima de carga"
            )
        
        # Botón aplicar filtros
        if st.button("✅ Aplicar Filtros", use_container_width=True, type="primary"):
            # Guardar filtros en session_state
            st.session_state.filters_applied = {
                'cit_names': selected_cits if selected_cits else None,
                'provincias': selected_provincias if selected_provincias else None,
                'estado': estado.lower() if estado != 'Todos' else None,
                'fecha_desde': datetime.combine(fecha_desde, datetime.min.time()) if fecha_desde else None,
                'fecha_hasta': datetime.combine(fecha_hasta, datetime.max.time()) if fecha_hasta else None
            }
            # Invalidar caché del mapa
            st.session_state.map_cache = {}
            st.rerun()
        
        # Limpiar filtros
        if st.button("🔄 Limpiar Filtros", use_container_width=True):
            st.session_state.filters_applied = {}
            st.session_state.map_cache = {}
            st.rerun()
        
        # Mostrar chips de filtros activos
        if st.session_state.get('filters_applied', {}):
            st.markdown("---")
            st.markdown("**Filtros Activos:**")
            filters = st.session_state.filters_applied
            
            if filters.get('cit_names'):
                st.markdown(f"🏢 CIT: `{', '.join(filters['cit_names'][:2])}{'...' if len(filters['cit_names']) > 2 else ''}`")
            if filters.get('provincias'):
                st.markdown(f"📍 Provincias: `{', '.join(filters['provincias'][:2])}{'...' if len(filters['provincias']) > 2 else ''}`")
            if filters.get('estado'):
                st.markdown(f"⚡ Estado: `{filters['estado'].title()}`")
            if filters.get('fecha_desde') or filters.get('fecha_hasta'):
                desde = filters.get('fecha_desde', '').strftime('%d/%m/%Y') if filters.get('fecha_desde') else '...'
                hasta = filters.get('fecha_hasta', '').strftime('%d/%m/%Y') if filters.get('fecha_hasta') else '...'
                st.markdown(f"📅 Fechas: `{desde} - {hasta}`")

def show_home_page():
    """Página principal moderna con mapa integrado"""
    # Título compacto
    st.markdown("""
    <div style="text-align: center; padding: 1.5rem 0;">
        <h1 style="font-size: 2.2rem; font-weight: 700; color: #111827; margin: 0;">
            🏢 Mapa CIT - Centros de Innovación Territorial
        </h1>
    </div>
    """, unsafe_allow_html=True)
    
    # Renderizar sidebar con filtros (P0)
    render_filters_sidebar()
    
    # KPIs compactos
    show_kpi_cards_compact()
    
    # MAPA PRINCIPAL - Carga optimizada con caché
    show_cached_map()
    
    # Acciones rápidas debajo del mapa (Textos actualizados según UX writing)
    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        if st.button("📥 Exportar", key="btn_download", use_container_width=True, help="Exportar mapa interactivo (HTML)"):
            st.session_state.current_page = 'exportar'
            st.rerun()
    with col2:
        if st.button("📊 Estadísticas", key="btn_stats", use_container_width=True, help="Ver estadísticas detalladas"):
            st.session_state.show_stats = not st.session_state.get('show_stats', False)
            st.rerun()
    with col3:
        if st.button("⚙️ Panel Admin", key="btn_admin_quick", use_container_width=True, help="Acceder al panel de administración"):
            st.session_state.current_page = 'admin'
            st.rerun()
    
    # Estadísticas expandibles
    if st.session_state.get('show_stats', False):
        st.markdown("---")
        show_data_summary()

def show_cached_map():
    """Muestra el mapa con caché inteligente para carga rápida y filtros aplicados"""
    try:
        from modules.database_manager import DatabaseManager
        from modules.map_builder import MapBuilder
        from streamlit_folium import st_folium
        import hashlib
        import json
        
        # Obtener timestamp para invalidación de caché
        db_manager = DatabaseManager()
        cache_key = db_manager.get_last_update_timestamp()
        
        # Agregar filtros a la cache key si existen (P0)
        filters = st.session_state.get('filters_applied', {})
        if filters:
            filter_key = json.dumps(filters, sort_keys=True, default=str)
            cache_key = f"{cache_key}_{hashlib.md5(filter_key.encode()).hexdigest()}"
        
        # Inicializar cache si no existe
        if 'map_cache' not in st.session_state:
            st.session_state.map_cache = {}
        
        # Verificar si tenemos mapa cacheado
        if cache_key in st.session_state.map_cache:
            # RUTA RÁPIDA: Usar mapa cacheado
            mapa = st.session_state.map_cache[cache_key]
            st_folium(mapa, width=1400, height=650, returned_objects=[])
        else:
            # RUTA LENTA: Generar nuevo mapa
            with st.spinner("🗺️ Cargando mapa..."):
                # Aplicar filtros si existen
                if filters:
                    processed_data = db_manager.filter_cit_data(
                        cit_names=filters.get('cit_names'),
                        provincias=filters.get('provincias'),
                        estado=filters.get('estado'),
                        fecha_desde=filters.get('fecha_desde'),
                        fecha_hasta=filters.get('fecha_hasta')
                    )
                else:
                    processed_data = db_manager.get_active_cit_data()
                
                if processed_data:
                    map_builder = MapBuilder()
                    mapa = map_builder.create_map(processed_data)
                    
                    # Guardar en caché
                    st.session_state.map_cache[cache_key] = mapa
                    
                    # Mostrar mapa
                    st_folium(mapa, width=1400, height=650, returned_objects=[])
                else:
                    st.info("📁 No hay datos CIT que coincidan con los filtros aplicados.")
                    
    except Exception as e:
        st.error(f"Error al cargar el mapa: {str(e)}")

def show_kpi_cards_compact():
    """KPIs compactos mejorados con iconos y tooltips usando componentes Streamlit"""
    try:
        from modules.database_manager import DatabaseManager
        
        db_manager = DatabaseManager()
        stats = db_manager.get_database_stats()
        
        # KPIs usando st.metric con diseño mejorado
        cols = st.columns(4)
        
        with cols[0]:
            st.markdown('<div class="kpi-icon primary" style="margin: 0 auto 8px; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: rgba(37, 99, 235, 0.1); font-size: 20px;">🏢</div>', unsafe_allow_html=True)
            st.metric(
                label="CIT Activos",
                value=stats['cit_activos'],
                help="Centros de Innovación Territorial activos"
            )
        
        with cols[1]:
            st.markdown('<div class="kpi-icon success" style="margin: 0 auto 8px; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: rgba(22, 163, 74, 0.1); font-size: 20px;">📍</div>', unsafe_allow_html=True)
            st.metric(
                label="Sedes",
                value=stats['total_sedes_activas'],
                help="Ubicaciones físicas de los CIT"
            )
        
        with cols[2]:
            st.markdown('<div class="kpi-icon warning" style="margin: 0 auto 8px; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: rgba(245, 158, 11, 0.1); font-size: 20px;">🏘️</div>', unsafe_allow_html=True)
            st.metric(
                label="Municipios",
                value=stats['total_municipios_activos'],
                help="Total de municipios en áreas de influencia"
            )
        
        with cols[3]:
            st.markdown('<div class="kpi-icon info" style="margin: 0 auto 8px; width: 40px; height: 40px; display: flex; align-items: center; justify-content: center; border-radius: 8px; background: rgba(14, 165, 233, 0.1); font-size: 20px;">🌍</div>', unsafe_allow_html=True)
            st.metric(
                label="Geocodificación",
                value=f"{stats['porcentaje_geocodificado']:.0f}%",
                help="Porcentaje de ubicaciones geocodificadas"
            )
                
    except Exception as e:
        pass  # Silencioso si no hay DB

def show_kpi_cards():
    """Mostrar tarjetas KPI con skeleton loading"""
    try:
        # Importar solo cuando sea necesario
        from modules.database_manager import DatabaseManager
        
        with st.container():
            # Skeleton loading mientras carga
            loading_placeholder = st.empty()
            with loading_placeholder:
                st.markdown("""
                <div class="kpi-container">
                    <div class="kpi-card">
                        <div class="skeleton" style="width: 60px; height: 40px; margin: 0 auto;"></div>
                        <div class="skeleton" style="width: 80px; height: 16px; margin: 8px auto 0;"></div>
                    </div>
                    <div class="kpi-card">
                        <div class="skeleton" style="width: 60px; height: 40px; margin: 0 auto;"></div>
                        <div class="skeleton" style="width: 80px; height: 16px; margin: 8px auto 0;"></div>
                    </div>
                    <div class="kpi-card">
                        <div class="skeleton" style="width: 60px; height: 40px; margin: 0 auto;"></div>
                        <div class="skeleton" style="width: 80px; height: 16px; margin: 8px auto 0;"></div>
                    </div>
                    <div class="kpi-card">
                        <div class="skeleton" style="width: 60px; height: 40px; margin: 0 auto;"></div>
                        <div class="skeleton" style="width: 80px; height: 16px; margin: 8px auto 0;"></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            
            time.sleep(0.3)  # Simular carga
            
            # Cargar datos reales
            try:
                db_manager = DatabaseManager()
                stats = db_manager.get_database_stats()
                
                loading_placeholder.empty()
                
                st.markdown(f"""
                <div class="kpi-container">
                    <div class="kpi-card">
                        <span class="kpi-number">{stats['cit_activos']}</span>
                        <div class="kpi-label">CIT Activos</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">{stats['total_sedes_activas']}</span>
                        <div class="kpi-label">Sedes</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">{stats['total_municipios_activos']}</span>
                        <div class="kpi-label">Municipios</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">{stats['porcentaje_geocodificado']:.0f}%</span>
                        <div class="kpi-label">Ubicaciones listas</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
            except Exception as e:
                loading_placeholder.empty()
                st.markdown("""
                <div class="kpi-container">
                    <div class="kpi-card">
                        <span class="kpi-number">0</span>
                        <div class="kpi-label">CIT Activos</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">0</span>
                        <div class="kpi-label">Sedes</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">0</span>
                        <div class="kpi-label">Municipios</div>
                    </div>
                    <div class="kpi-card">
                        <span class="kpi-number">0%</span>
                        <div class="kpi-label">Ubicaciones listas</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
    except ImportError:
        # Fallback si no hay base de datos
        st.markdown("""
        <div class="kpi-container">
            <div class="kpi-card">
                <span class="kpi-number">0</span>
                <div class="kpi-label">CIT Activos</div>
            </div>
            <div class="kpi-card">
                <span class="kpi-number">0</span>
                <div class="kpi-label">Sedes</div>
            </div>
            <div class="kpi-card">
                <span class="kpi-number">0</span>
                <div class="kpi-label">Municipios</div>
            </div>
            <div class="kpi-card">
                <span class="kpi-number">0%</span>
                <div class="kpi-label">Ubicaciones listas</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

def show_data_summary():
    """Resumen de datos procesados desde base de datos"""
    try:
        from modules.database_manager import DatabaseManager
        
        db_manager = DatabaseManager()
        stats = db_manager.get_database_stats()
        
        st.markdown("### 📊 Estadísticas Detalladas")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total CIT", stats['total_cit_registros'])
        
        with col2:
            st.metric("CIT Activos", stats['cit_activos'])
        
        with col3:
            st.metric("Total Sedes", stats['total_sedes_activas'])
        
        with col4:
            st.metric("Geocodificación", f"{stats['porcentaje_geocodificado']:.0f}%")
        
        # Historial reciente
        st.markdown("#### 📋 Últimas Cargas")
        history = db_manager.get_cit_history()
        if history:
            import pandas as pd
            df = pd.DataFrame(history[:5])  # Solo últimas 5
            st.dataframe(
                df[['nombre_cit', 'fecha_carga', 'activo', 'total_municipios']], 
                use_container_width=True,
                hide_index=True
            )
        
    except Exception as e:
        st.error(f"Error cargando estadísticas: {str(e)}")

def show_mapa_page():
    """Página del mapa (carga diferida)"""
    st.markdown("## 🗺️ Mapa Interactivo")
    st.markdown("*Cargando geometrías y configurando visualización...*")
    
    # Importar módulos solo cuando sea necesario
    try:
        from modules.database_manager import DatabaseManager
        from modules.map_builder import MapBuilder
        from streamlit_folium import st_folium
        
        with st.spinner("Preparando mapa..."):
            db_manager = DatabaseManager()
            map_builder = MapBuilder()
            
            # Cargar datos
            processed_data = db_manager.get_active_cit_data()
            
            if processed_data:
                # Crear mapa
                mapa = map_builder.create_map(processed_data)
                
                # Mostrar mapa
                map_data = st_folium(
                    mapa, 
                    width=1400, 
                    height=700,
                    returned_objects=["bounds"],
                    debug=False
                )
                
                # Información adicional
                st.markdown("### 📊 Información del Mapa")
                for cit_data in processed_data:
                    nombre_cit = cit_data.get('nombre_cit', 'CIT Sin Nombre')
                    municipios_en_area = len([m for m in cit_data['municipios'] if m.get('en_area_influencia', False)])
                    
                    with st.expander(f"CIT: {nombre_cit}"):
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Municipios en área", municipios_en_area)
                            st.metric("Total sedes", len(cit_data.get('sedes', [])))
                        with col2:
                            df_municipios = pd.DataFrame(cit_data['municipios'])
                            if not df_municipios.empty:
                                st.dataframe(
                                    df_municipios[['nombre', 'poblacion', 'distancia_km', 'en_area_influencia']],
                                    use_container_width=True
                                )
            else:
                st.info("No hay datos para mostrar en el mapa. Carga archivos Excel desde el panel de administración.")
                
    except Exception as e:
        st.error(f"Error cargando el mapa: {str(e)}")
        if st.button("🔄 Reintentar", type="primary"):
            st.rerun()

def show_exportar_page():
    """Página de exportación"""
    st.markdown("## 📥 Exportar Mapa")
    
    try:
        from modules.database_manager import DatabaseManager
        from modules.map_builder import MapBuilder
        
        db_manager = DatabaseManager()
        processed_data = db_manager.get_active_cit_data()
        
        if processed_data:
            st.markdown("### Generar archivo HTML")
            
            col1, col2 = st.columns(2)
            with col1:
                filename = st.text_input(
                    "Nombre del archivo",
                    value=f"mapa_cit_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                    help="Nombre del archivo HTML a generar"
                )
            
            with col2:
                st.markdown("<br>", unsafe_allow_html=True)  # Espaciado
                if st.button("📥 Generar y Descargar", type="primary", use_container_width=True):
                    with st.spinner("Generando mapa HTML..."):
                        try:
                            map_builder = MapBuilder()
                            mapa = map_builder.create_map(processed_data)
                            
                            # Crear directorio exports si no existe
                            import os
                            os.makedirs("exports", exist_ok=True)
                            
                            export_path = f"exports/{filename}.html"
                            mapa.save(export_path)
                            
                            # Leer archivo para descarga
                            with open(export_path, 'r', encoding='utf-8') as f:
                                html_content = f.read()
                            
                            st.success("✅ Mapa generado correctamente")
                            st.download_button(
                                label="⬇️ Descargar archivo HTML",
                                data=html_content,
                                file_name=f"{filename}.html",
                                mime="text/html",
                                type="primary"
                            )
                            
                        except Exception as e:
                            st.error(f"Error generando mapa: {str(e)}")
                            if st.button("🔄 Reintentar"):
                                st.rerun()
            
            # Mostrar archivos exportados
            import os
            if os.path.exists("exports"):
                exported_files = [f for f in os.listdir("exports") if f.endswith('.html')]
                if exported_files:
                    st.markdown("### 📁 Archivos Exportados")
                    for file in exported_files[-5:]:  # Mostrar últimos 5
                        st.markdown(f"- {file}")
        else:
            st.info("No hay datos para exportar. Carga archivos Excel desde el panel de administración.")
            
    except Exception as e:
        st.error(f"Error en exportación: {str(e)}")

def show_ayuda_page():
    """Página de ayuda"""
    st.markdown("## ❓ Ayuda")
    
    st.markdown("""
    ### 🏢 ¿Qué es Mapa CIT?
    
    Mapa CIT es una herramienta para visualizar las áreas de influencia de los **Centros de Innovación Territorial** de España.
    
    ### 🗺️ Cómo usar el mapa
    
    1. **Ver Mapa**: Navega a la sección de mapa para explorar las áreas de influencia
    2. **Exportar**: Descarga el mapa como archivo HTML para usar sin conexión
    3. **Administración**: Accede con código para cargar nuevos datos desde Excel
    
    ### 📊 Interpretación de datos
    
    - **🏢 Sedes CIT**: Ubicaciones físicas de los centros
    - **🟢 Municipios en área**: Municipios dentro del área de influencia
    - **🟠 Municipios fuera**: Municipios fuera del área de influencia
    - **📐 Áreas de influencia**: Polígonos que delimitan el alcance de cada sede
    
    ### 🔧 Panel de Administración
    
    El acceso está protegido por código. Permite:
    - Cargar archivos Excel con datos de municipios
    - Gestionar datos existentes
    - Configurar parámetros de procesamiento
    
    ### 📋 Formato de archivos Excel
    
    Los archivos deben contener:
    - **Municipio**: Nombre del municipio
    - **Población**: Número de habitantes (opcional)
    - **Área de Influencia**: Sede CIT asignada o indicador de inclusión
    
    ### 🆘 Problemas frecuentes
    
    - **Mapa no carga**: Verifica que hay datos cargados
    - **Exportación falla**: Intenta con un nombre de archivo diferente
    - **Geocodificación lenta**: Es normal, se procesan ubicaciones una por una
    
    ### 📞 Soporte
    
    Para problemas técnicos o dudas sobre funcionalidades, contacta al administrador del sistema.
    """)

def show_admin_page():
    """Página de administración con autenticación"""
    st.markdown("## ⚙️ Panel de Administración")
    
    # Verificar sesión actual
    if not check_admin_session():
        st.markdown("### 🔐 Acceso Restringido")
        st.markdown("*Introduce tu código de administración*")
        
        # Verificar intentos fallidos
        if st.session_state.admin_attempts >= 3:
            st.error("🚫 Demasiados intentos fallidos. Espera 5 minutos.")
            return
        
        # Formulario de autenticación
        with st.form("admin_login"):
            codigo = st.text_input("Código de administración", type="password")
            submitted = st.form_submit_button("🔓 Acceder", type="primary")
            
            if submitted:
                # Código de administración (cambiar por uno seguro)
                ADMIN_CODE = "CIT2025"
                
                if codigo == ADMIN_CODE:
                    st.session_state.admin_authenticated = True
                    st.session_state.admin_session_time = time.time()
                    st.session_state.admin_attempts = 0
                    st.success("✅ Acceso concedido")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.session_state.admin_attempts += 1
                    intentos_restantes = 3 - st.session_state.admin_attempts
                    st.error(f"❌ Código incorrecto. Te quedan {intentos_restantes} intentos.")
        
        st.markdown("---")
        st.info("💡 La sesión de administración dura 24 horas")
        
    else:
        # Panel de administración autenticado
        st.success(f"✅ Sesión activa - Administrador")
        
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("🚪 Cerrar Sesión", type="secondary"):
                st.session_state.admin_authenticated = False
                st.session_state.admin_session_time = None
                st.rerun()
        
        # Cargar interfaz completa de administración
        show_admin_interface()

def show_admin_interface():
    """Interfaz completa de administración"""
    try:
        # Importar módulos de administración
        from modules.database_manager import DatabaseManager
        from modules.excel_processor import ExcelProcessor
        from modules.geocoding_service import GeocodingService
        from modules.influence_calculator import InfluenceCalculator
        from modules.map_builder import MapBuilder
        from modules.cache_manager import CacheManager
        
        # Inicializar servicios
        cache_manager = CacheManager()
        geocoding_service = GeocodingService(cache_manager)
        excel_processor = ExcelProcessor()
        influence_calculator = InfluenceCalculator()
        map_builder = MapBuilder()
        db_manager = DatabaseManager()
        
        # Tabs de administración
        tab1, tab2, tab3 = st.tabs(["📁 Cargar Datos", "🗂️ Gestión BD", "📊 Estadísticas"])
        
        with tab1:
            st.markdown("### Cargar archivo Excel")
            
            uploaded_file = st.file_uploader(
                "Selecciona un archivo Excel",
                type=['xlsx', 'xls'],
                help="El archivo debe contener información de municipios y sede CIT"
            )
            
            if uploaded_file is not None:
                try:
                    with st.spinner("Procesando archivo Excel..."):
                        excel_data = excel_processor.process_file(uploaded_file)
                    
                    if excel_data:
                        st.success(f"✅ Archivo procesado: {len(excel_data['municipios'])} municipios")
                        
                        with st.expander("Vista previa"):
                            st.write(f"**CIT:** {excel_data['sede_info']['cit_principal']}")
                            st.write(f"**Sedes:** {len(excel_data['sede_info']['sedes'])}")
                            
                            df_preview = pd.DataFrame(excel_data['municipios'][:10])
                            st.dataframe(df_preview, use_container_width=True)
                        
                        if st.button("🌍 Geocodificar y Guardar", type="primary"):
                            with st.spinner("Geocodificando ubicaciones..."):
                                # Geocodificar municipios
                                municipios_procesados = []
                                for municipio in excel_data['municipios']:
                                    coords = geocoding_service.geocode_location(municipio['nombre'])
                                    if coords:
                                        municipio['coordenadas'] = coords
                                    municipios_procesados.append(municipio)
                                
                                # Geocodificar sedes
                                sedes_procesadas = []
                                for sede in excel_data['sede_info']['sedes']:
                                    coords = geocoding_service.geocode_location(sede['nombre'])
                                    if coords:
                                        sede['coordenadas'] = coords
                                    sedes_procesadas.append(sede)
                                
                                # Calcular áreas de influencia (todos los municipios están en el área)
                                municipios_con_area = municipios_procesados
                                for municipio in municipios_con_area:
                                    municipio['en_area_influencia'] = True
                                
                                # Guardar en DB
                                db_manager.save_cit_data(
                                    nombre_cit=excel_data['sede_info']['cit_principal'],
                                    archivo_original=uploaded_file.name,
                                    sedes_data=sedes_procesadas,
                                    municipios_data=municipios_con_area,
                                    radio_influencia=30.0
                                )
                                
                                # INVALIDAR CACHÉ
                                if 'map_cache' in st.session_state:
                                    st.session_state.map_cache = {}
                                st.cache_data.clear()
                                
                                st.success("✅ Datos procesados y guardados")
                                time.sleep(1)
                                st.rerun()
                
                except Exception as e:
                    st.error(f"❌ Error procesando archivo: {str(e)}")
        
        with tab2:
            st.markdown("### 🗂️ Gestión de Base de Datos")
            
            try:
                # Mostrar CITs disponibles
                cit_names = db_manager.get_cit_names()
                if cit_names:
                    st.markdown("**CITs en base de datos:**")
                    selected_cit = st.selectbox("Seleccionar CIT:", [""] + cit_names)
                    
                    if selected_cit:
                        col1, col2 = st.columns(2)
                        with col1:
                            if st.button(f"🗑️ Eliminar {selected_cit}", type="secondary"):
                                try:
                                    deleted_count = db_manager.delete_cit_by_name(selected_cit)
                                    st.success(f"✅ Eliminados {deleted_count} registros")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error: {str(e)}")
                else:
                    st.info("No hay CITs en la base de datos")
            
            except Exception as e:
                st.error(f"Error accediendo a BD: {str(e)}")
        
        with tab3:
            st.markdown("### 📊 Estadísticas del Sistema")
            
            try:
                stats = db_manager.get_database_stats()
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total CIT", stats['total_cit_registros'])
                with col2:
                    st.metric("CIT Activos", stats['cit_activos'])
                with col3:
                    st.metric("Municipios", stats['total_municipios_activos'])
                with col4:
                    st.metric("Geocodificados", f"{stats['porcentaje_geocodificado']:.1f}%")
                
                # Historial
                st.markdown("### 📋 Historial de Cargas")
                history = db_manager.get_cit_history()
                if history:
                    df_history = pd.DataFrame(history)
                    st.dataframe(
                        df_history[['nombre_cit', 'fecha_carga', 'activo', 'total_municipios']],
                        use_container_width=True
                    )
            
            except Exception as e:
                st.error(f"Error cargando estadísticas: {str(e)}")
        
    except ImportError as e:
        st.error(f"Error importando módulos: {str(e)}")

def render_top_bar():
    """Barra superior mínima con búsqueda global"""
    st.markdown("""
    <div class="top-bar">
        <div class="top-bar-brand">
            <span style="font-size: 24px;">🗺️</span>
            <span>CIT Mapper</span>
        </div>
        <div class="global-search">
            <input type="text" placeholder="Buscar municipios, CITs...  " id="global-search-input" />
            <span class="global-search-kbd">⌘K</span>
        </div>
        <div class="top-bar-actions">
            <button class="btn btn-ghost" onclick="toggleSidebar()">
                <span style="font-size: 20px;">☰</span>
            </button>
        </div>
    </div>
    <script>
        function toggleSidebar() {
            document.querySelector('.sidebar')?.classList.toggle('open');
        }
        // Búsqueda global con ⌘K/Ctrl+K
        document.addEventListener('keydown', function(e) {
            if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
                e.preventDefault();
                document.getElementById('global-search-input')?.focus();
            }
        });
    </script>
    """, unsafe_allow_html=True)

def main():
    """Función principal"""
    load_css()  # Cargar CSS externo
    init_session_state()
    render_top_bar()  # Barra superior moderna
    render_navigation()
    
    # Enrutamiento de páginas
    if st.session_state.current_page == 'home':
        show_home_page()
    elif st.session_state.current_page == 'mapa':
        show_mapa_page()
    elif st.session_state.current_page == 'exportar':
        show_exportar_page()
    elif st.session_state.current_page == 'ayuda':
        show_ayuda_page()
    elif st.session_state.current_page == 'admin':
        show_admin_page()

if __name__ == "__main__":
    main()
