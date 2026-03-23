
import streamlit as st
import pandas as pd
import time
from datetime import datetime

# Configuración de la página
st.set_page_config(
    page_title="Mapa - Centros de Innovación Territorial",
    page_icon="📍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado para el diseño limpio
st.markdown("""
<style>
    /* Navegación superior */
    .nav-container {
        background: white;
        border-bottom: 1px solid #E5E7EB;
        padding: 1rem 0;
        margin: -1rem -1rem 2rem -1rem;
        position: sticky;
        top: 0;
        z-index: 100;
    }
    
    .nav-menu {
        display: flex;
        justify-content: center;
        gap: 2rem;
        align-items: center;
    }
    
    .nav-item {
        padding: 0.5rem 1rem;
        border-radius: 8px;
        text-decoration: none;
        color: #6B7280;
        font-weight: 500;
        transition: all 0.2s;
    }
    
    .nav-item:hover {
        background: #F3F4F6;
        color: #2563EB;
    }
    
    .nav-item.active {
        background: #2563EB;
        color: white;
    }
    
    /* Hero section */
    .hero-container {
        text-align: center;
        padding: 3rem 0;
        background: white;
        border-radius: 12px;
        margin-bottom: 2rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }
    
    .hero-title {
        font-size: 2.5rem;
        font-weight: 700;
        color: #111827;
        margin-bottom: 1rem;
    }
    
    .hero-subtitle {
        font-size: 1.25rem;
        color: #6B7280;
        margin-bottom: 2rem;
        font-weight: 400;
    }
    
    /* KPI Cards */
    .kpi-container {
        display: flex;
        gap: 1.5rem;
        margin: 2rem 0;
        justify-content: center;
    }
    
    .kpi-card {
        background: white;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        box-shadow: 0 2px 6px rgba(0,0,0,0.1);
        min-width: 150px;
        flex: 1;
        max-width: 200px;
    }
    
    .kpi-number {
        font-size: 2.5rem;
        font-weight: 700;
        color: #2563EB;
        display: block;
        line-height: 1;
    }
    
    .kpi-label {
        font-size: 0.875rem;
        color: #6B7280;
        font-weight: 500;
        margin-top: 0.5rem;
    }
    
    /* Botones principales */
    .cta-buttons {
        display: flex;
        gap: 1rem;
        justify-content: center;
        margin: 2rem 0;
    }
    
    .btn-primary {
        background: #2563EB !important;
        color: white !important;
        padding: 0.75rem 2rem !important;
        border-radius: 8px !important;
        border: none !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        min-height: 44px !important;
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
    if 'admin_attempts' not in st.session_state:
        st.session_state.admin_attempts = 0
    if 'processed_data' not in st.session_state:
        st.session_state.processed_data = []

def render_header():
    """Renderizar cabecera con logo y título"""
    # CSS para que el logo sea cuadrado sin redondeado
    st.markdown("""
    <style>
        [data-testid="stImage"] img {
            border-radius: 0 !important;
        }
    </style>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 4])
    with col1:
        st.image("attached_assets/REDCIT_H_POS_COMP_RGB_versión digital (2) (2)_1760513937741.png", width=150)
    with col2:
        st.markdown("""
        <div style="display: flex; align-items: center; height: 100%;">
            <h1 style="font-size: 2rem; font-weight: 700; color: #111827; margin: 0;">
                Mapa - Centros de Innovación Territorial
            </h1>
        </div>
        """, unsafe_allow_html=True)
    st.markdown("---")

def set_admin_cookie():
    """Establece una cookie para persistir la sesión de admin (sin expiración)"""
    # JavaScript para establecer cookie persistente (sin fecha de expiración = sesión del navegador)
    st.markdown("""
    <script>
        document.cookie = "cit_admin_logged=true; path=/";
        var urlParams = new URLSearchParams(window.location.search);
        urlParams.set('admin', '1');
        var newUrl = window.location.pathname + '?' + urlParams.toString();
        if (window.location.search.indexOf('admin=1') === -1) {
            window.history.replaceState({}, '', newUrl);
        }
    </script>
    """, unsafe_allow_html=True)

def get_admin_cookie():
    """Lee la cookie de sesión de admin desde el navegador"""
    # JavaScript para leer cookie y establecer query param
    cookie_script = """
    <script>
        function getCookie(name) {
            var nameEQ = name + "=";
            var ca = document.cookie.split(';');
            for(var i=0; i < ca.length; i++) {
                var c = ca[i];
                while (c.charAt(0)==' ') c = c.substring(1,c.length);
                if (c.indexOf(nameEQ) == 0) return c.substring(nameEQ.length,c.length);
            }
            return null;
        }
        var isAdmin = getCookie("cit_admin_logged");
        if (isAdmin === "true") {
            var urlParams = new URLSearchParams(window.location.search);
            urlParams.set('admin', '1');
            var newUrl = window.location.pathname + '?' + urlParams.toString();
            if (window.location.search.indexOf('admin=1') === -1) {
                window.history.replaceState({}, '', newUrl);
            }
        }
    </script>
    """
    st.markdown(cookie_script, unsafe_allow_html=True)

def clear_admin_cookie():
    """Elimina la cookie de sesión de admin"""
    st.markdown("""
    <script>
        document.cookie = "cit_admin_logged=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;";
        var urlParams = new URLSearchParams(window.location.search);
        urlParams.delete('admin');
        var newUrl = window.location.pathname;
        if (urlParams.toString()) {
            newUrl += '?' + urlParams.toString();
        }
        window.history.replaceState({}, '', newUrl);
    </script>
    """, unsafe_allow_html=True)

def check_admin_session():
    """Verificar sesión de administrador simple (sin expiración)"""
    # Leer desde query params (inyectados por JavaScript desde cookie)
    query_params = st.query_params
    if 'admin' in query_params and query_params['admin'] == '1':
        st.session_state.admin_authenticated = True
        return True
    
    # Fallback a verificación de session_state
    return st.session_state.admin_authenticated

def show_home_page():
    """Página principal moderna con mapa integrado"""
    # KPIs compactos
    show_kpi_cards_compact()
    
    # MAPA PRINCIPAL - Carga optimizada con caché
    show_cached_map()

def show_cached_map():
    """Muestra el mapa con caché inteligente para carga rápida"""
    try:
        from modules.database_manager import DatabaseManager
        from modules.map_builder import MapBuilder
        from streamlit_folium import st_folium
        import hashlib
        
        # Contenedor con altura fija para evitar saltos visuales
        map_container = st.container()
        
        with map_container:
            # Obtener timestamp para invalidación de caché
            db_manager = DatabaseManager()
            cache_key = db_manager.get_last_update_timestamp()
            
            # Inicializar cache si no existe
            if 'map_cache' not in st.session_state:
                st.session_state.map_cache = {}
            
            # Verificar si tenemos mapa cacheado
            if cache_key in st.session_state.map_cache:
                # RUTA RÁPIDA: Usar mapa cacheado
                mapa = st.session_state.map_cache[cache_key]
                st_folium(mapa, width=1400, height=650, returned_objects=[])
            else:
                # RUTA LENTA: Generar nuevo mapa con placeholder de altura fija
                placeholder = st.empty()
                with placeholder.container():
                    st.markdown("""
                    <div style="height: 650px; display: flex; align-items: center; justify-content: center; background: #f0f0f0; border-radius: 8px;">
                        <div style="text-align: center;">
                            <div style="font-size: 1.2rem; color: #666;">Cargando mapa...</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                processed_data = db_manager.get_active_cit_data()
                
                if processed_data:
                    map_builder = MapBuilder()
                    mapa = map_builder.create_map(processed_data)
                    
                    # Guardar en caché
                    st.session_state.map_cache = {cache_key: mapa}
                    
                    # Reemplazar placeholder con mapa real
                    with placeholder.container():
                        st_folium(mapa, width=1400, height=650, returned_objects=[])
                else:
                    placeholder.info("No hay datos CIT cargados. Ve al Panel Admin para subir archivos Excel.")
                    
    except Exception as e:
        st.error(f"Error al cargar el mapa: {str(e)}")

def show_kpi_cards_compact():
    """KPIs compactos en una fila"""
    try:
        from modules.database_manager import DatabaseManager
        
        db_manager = DatabaseManager()
        stats = db_manager.get_database_stats()
        
        cols = st.columns(3)
        with cols[0]:
            st.metric("CIT Activos", stats['cit_activos'], delta=None)
        with cols[1]:
            st.metric("Sedes", stats['total_sedes_activas'], delta=None)
        with cols[2]:
            st.metric("Municipios", stats['total_municipios_activos'], delta=None)
                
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
        
        st.markdown("### Estadísticas Detalladas")
        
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
        st.markdown("#### Últimas Cargas")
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

def show_estadisticas_page():
    """Página de estadísticas de CITs sin mapa"""
    st.markdown("## Estadísticas")
    
    try:
        from modules.database_manager import DatabaseManager
        
        db_manager = DatabaseManager()
        processed_data = db_manager.get_active_cit_data()
        
        if processed_data:
            # Diseño de tarjetas mejorado para estadísticas
            for idx, cit_data in enumerate(processed_data):
                nombre_cit = cit_data.get('nombre_cit', 'CIT Sin Nombre')
                municipios_en_area = len([m for m in cit_data['municipios'] if m.get('en_area_influencia', False)])
                total_sedes = len(cit_data.get('sedes', []))
                total_poblacion = sum([m.get('poblacion', 0) for m in cit_data['municipios'] if m.get('en_area_influencia', False)])
                
                # Colores suaves para las tarjetas
                gradients = [
                    "linear-gradient(135deg, #a8c0ff 0%, #c2e9fb 100%)",
                    "linear-gradient(135deg, #fbc2eb 0%, #fad0c4 100%)",
                    "linear-gradient(135deg, #84fab0 0%, #8fd3f4 100%)",
                    "linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%)",
                    "linear-gradient(135deg, #d299c2 0%, #fef9d7 100%)"
                ]
                gradient = gradients[idx % len(gradients)]
                
                # Formatear población con punto como separador de miles
                poblacion_formateada = f"{total_poblacion:,}".replace(",", ".")
                
                # Tarjeta con diseño atractivo
                st.markdown(f"""
                <div style="background: {gradient}; 
                            padding: 2rem; border-radius: 16px; margin-bottom: 1.5rem; color: #333;
                            box-shadow: 0 10px 30px rgba(0,0,0,0.15);">
                    <h2 style="margin: 0 0 1.5rem 0; color: #333; font-size: 1.8rem;">{nombre_cit}</h2>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1.5rem;">
                        <div style="background: rgba(255,255,255,0.5); padding: 1rem; border-radius: 12px; text-align: center;">
                            <div style="font-size: 2.5rem; font-weight: bold; color: #333;">{municipios_en_area}</div>
                            <div style="opacity: 0.8; margin-top: 0.5rem; color: #555;">Municipios</div>
                        </div>
                        <div style="background: rgba(255,255,255,0.5); padding: 1rem; border-radius: 12px; text-align: center;">
                            <div style="font-size: 2.5rem; font-weight: bold; color: #333;">{total_sedes}</div>
                            <div style="opacity: 0.8; margin-top: 0.5rem; color: #555;">Sedes</div>
                        </div>
                        <div style="background: rgba(255,255,255,0.5); padding: 1rem; border-radius: 12px; text-align: center;">
                            <div style="font-size: 2.5rem; font-weight: bold; color: #333;">{poblacion_formateada}</div>
                            <div style="opacity: 0.8; margin-top: 0.5rem; color: #555;">Población Total</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Mostrar tabla de municipios en un contenedor expandible
                with st.expander(f"Ver detalle de municipios - {nombre_cit}"):
                    df_municipios = pd.DataFrame(cit_data['municipios'])
                    if not df_municipios.empty:
                        st.dataframe(
                            df_municipios[['nombre', 'poblacion', 'en_area_influencia']],
                            use_container_width=True,
                            hide_index=True
                        )
        else:
            st.info("No hay datos disponibles. Carga archivos Excel desde el panel de administración.")
            
    except Exception as e:
        st.error(f"Error cargando estadísticas: {str(e)}")
        if st.button("Reintentar", type="primary"):
            st.rerun()

def show_exportar_page():
    """Página de exportación"""
    st.markdown("## Exportar Mapa")
    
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
                if st.button("Generar y Descargar", type="primary", use_container_width=True):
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
                            
                            st.success("Mapa generado correctamente")
                            st.download_button(
                                label="Descargar archivo HTML",
                                data=html_content,
                                file_name=f"{filename}.html",
                                mime="text/html",
                                type="primary"
                            )
                            
                        except Exception as e:
                            st.error(f"Error generando mapa: {str(e)}")
                            if st.button("Reintentar"):
                                st.rerun()
            
            # Mostrar archivos exportados
            import os
            if os.path.exists("exports"):
                exported_files = [f for f in os.listdir("exports") if f.endswith('.html')]
                if exported_files:
                    st.markdown("### Archivos Exportados")
                    for file in exported_files[-5:]:  # Mostrar últimos 5
                        st.markdown(f"- {file}")
        else:
            st.info("No hay datos para exportar. Carga archivos Excel desde el panel de administración.")
            
    except Exception as e:
        st.error(f"Error en exportación: {str(e)}")

def show_ayuda_page():
    """Página de ayuda"""
    st.markdown("## Ayuda")
    
    st.markdown("""
    ### ¿Qué es Mapa CIT?
    
    Mapa CIT es una herramienta para visualizar las áreas de influencia de los **Centros de Innovación Territorial** de España.
    
    ### Cómo usar el mapa
    
    1. **Ver Mapa**: Navega a la sección de mapa para explorar las áreas de influencia
    2. **Exportar**: Descarga el mapa como archivo HTML para usar sin conexión
    3. **Administración**: Accede con código para cargar nuevos datos desde Excel
    
    ### Interpretación de datos
    
    - **Sedes CIT**: Ubicaciones físicas de los centros
    - **Municipios en área**: Municipios dentro del área de influencia
    - **Municipios fuera**: Municipios fuera del área de influencia
    - **Áreas de influencia**: Polígonos que delimitan el alcance de cada sede
    
    ### Panel de Administración
    
    El acceso está protegido por código. Permite:
    - Cargar archivos Excel con datos de municipios
    - Gestionar datos existentes
    - Configurar parámetros de procesamiento
    
    ### Formato de archivos Excel
    
    Los archivos deben contener:
    - **Municipio**: Nombre del municipio
    - **Población**: Número de habitantes (opcional)
    - **Área de Influencia**: Sede CIT asignada o indicador de inclusión
    
    ### Problemas frecuentes
    
    - **Mapa no carga**: Verifica que hay datos cargados
    - **Exportación falla**: Intenta con un nombre de archivo diferente
    - **Geocodificación lenta**: Es normal, se procesan ubicaciones una por una
    
    ### Soporte
    
    Para problemas técnicos o dudas sobre funcionalidades, contacta al administrador del sistema.
    """)

def generate_changelog():
    """Genera el historial completo de versiones y mejoras de la aplicacion"""
    changelog = [
        {"Version": "v1.0.0", "Fecha": "2025-01-31", "Categoria": "Lanzamiento inicial",
         "Descripcion": "Primera version de CIT Mapper con Streamlit, geocodificacion con Nominatim, mapas Folium y procesamiento de Excel"},
        {"Version": "v1.0.0", "Fecha": "2025-01-31", "Categoria": "Geocodificacion",
         "Descripcion": "Integracion con API Nominatim (OpenStreetMap) para geocodificar municipios y sedes en España"},
        {"Version": "v1.0.0", "Fecha": "2025-01-31", "Categoria": "Cache",
         "Descripcion": "Sistema de cache JSON para coordenadas geocodificadas, reduciendo llamadas a la API"},
        {"Version": "v1.0.0", "Fecha": "2025-01-31", "Categoria": "Mapa",
         "Descripcion": "Generacion de mapas interactivos con Folium mostrando sedes CIT y municipios"},
        {"Version": "v1.1.0", "Fecha": "2025-01-31", "Categoria": "Multi-sede",
         "Descripcion": "Soporte para multiples sedes por CIT (principal y secundarias) con deteccion automatica desde Excel"},
        {"Version": "v1.1.0", "Fecha": "2025-01-31", "Categoria": "Geocodificacion",
         "Descripcion": "Mejora de precision en geocodificacion: ranking avanzado de resultados, filtrado por tipo de lugar y normalizacion de nombres"},
        {"Version": "v1.1.0", "Fecha": "2025-01-31", "Categoria": "Areas de influencia",
         "Descripcion": "Calculo de areas de influencia basado en proximidad a la sede mas cercana usando formula de Haversine"},
        {"Version": "v1.1.0", "Fecha": "2025-01-31", "Categoria": "Mapa",
         "Descripcion": "Marcadores diferenciados para sedes principales vs secundarias, poligonos de area por sede"},
        {"Version": "v1.2.0", "Fecha": "2025-01-31", "Categoria": "Base de datos",
         "Descripcion": "Integracion con PostgreSQL para almacenamiento persistente de datos CIT"},
        {"Version": "v1.2.0", "Fecha": "2025-01-31", "Categoria": "Mapa progresivo",
         "Descripcion": "Cada Excel cargado se acumula en el mapa general, construyendo el mapa de todos los CIT"},
        {"Version": "v1.2.0", "Fecha": "2025-01-31", "Categoria": "Gestion de datos",
         "Descripcion": "Funcionalidad de activar/desactivar CIT y eliminacion completa con limpieza de BD"},
        {"Version": "v1.2.0", "Fecha": "2025-01-31", "Categoria": "Cobertura inteligente",
         "Descripcion": "Ajuste automatico de radio para incluir TODOS los municipios del Excel con margen de seguridad del 20%"},
        {"Version": "v1.3.0", "Fecha": "2025-01-31", "Categoria": "Interfaz",
         "Descripcion": "Rediseño completo: titulo 'Mapa CIT' con gradiente, sidebar colapsado, mapa principal mas grande (1400x700px)"},
        {"Version": "v1.3.0", "Fecha": "2025-01-31", "Categoria": "Terminologia",
         "Descripcion": "Correccion de 'Centros de Innovacion Tecnologica' a 'Centros de Innovacion Territorial'"},
        {"Version": "v1.3.0", "Fecha": "2025-01-31", "Categoria": "Estadisticas",
         "Descripcion": "Cards de estadisticas con diseño atractivo y colores distintivos por CIT"},
        {"Version": "v2.0.0", "Fecha": "2025-10-14", "Categoria": "Rendimiento",
         "Descripcion": "Sistema de cache inteligente con st.cache_data: primera carga ~141ms, recargas ~586ms (94% mas rapido)"},
        {"Version": "v2.0.0", "Fecha": "2025-10-14", "Categoria": "Home page",
         "Descripcion": "Mapa visible directamente sin navegacion adicional, KPIs compactos en una fila (4 metricas)"},
        {"Version": "v2.0.0", "Fecha": "2025-10-14", "Categoria": "Cache de mapa",
         "Descripcion": "Cache de mapa Folium en session_state con invalidacion automatica al subir nuevos Excel"},
        {"Version": "v2.0.0", "Fecha": "2025-10-14", "Categoria": "Estadisticas",
         "Descripcion": "Estadisticas expandibles/colapsables con historial de ultimas 5 cargas"},
        {"Version": "v3.0.0", "Fecha": "2026-03-10", "Categoria": "Navegacion",
         "Descripcion": "Sistema de tabs (Inicio, Estadisticas, Exportar, Admin) para navegacion instantanea sin recargas"},
        {"Version": "v3.0.0", "Fecha": "2026-03-10", "Categoria": "Interfaz",
         "Descripcion": "Eliminacion del sidebar, logo y titulo en cabecera fija sobre las pestañas"},
        {"Version": "v3.0.0", "Fecha": "2026-03-10", "Categoria": "Mapa",
         "Descripcion": "Contenedor de mapa con altura fija (650px) para evitar saltos visuales durante la carga"},
        {"Version": "v3.0.0", "Fecha": "2026-03-10", "Categoria": "Colores",
         "Descripcion": "Paleta de colores altamente diferenciada para areas de influencia: rojo, azul, verde, naranja, morado, cyan, magenta"},
        {"Version": "v3.0.0", "Fecha": "2026-03-10", "Categoria": "Estadisticas",
         "Descripcion": "Tarjetas con gradiente pastel mostrando Municipios, Sedes y Poblacion Total por CIT"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Filtro por distancia",
         "Descripcion": "Nuevo filtro automatico por radio (por defecto 30 km) al subir Excel sin filtrar"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Filtro por distancia",
         "Descripcion": "Checkbox para activar/desactivar el filtro (compatible con Excels ya filtrados manualmente)"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Filtro por distancia",
         "Descripcion": "Radio configurable entre 5 y 200 km, resumen visual de municipios incluidos vs descartados"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Barras de progreso",
         "Descripcion": "Barra de progreso visual para geocodificacion de municipios y sedes con texto de estado"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Rendimiento",
         "Descripcion": "Delay de geocodificacion reducido de 1.0s a 0.6s (40% mas rapido)"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Sesion admin",
         "Descripcion": "Login/logout simple con cookies del navegador, sesion persistente entre recargas sin expiracion automatica"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Eliminacion CIT",
         "Descripcion": "Invalidacion de cache al eliminar un CIT: mapa y estadisticas se actualizan correctamente"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Base de datos",
         "Descripcion": "Reconexion automatica a PostgreSQL con pool_pre_ping y pool_recycle para evitar desconexiones"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Excel processor",
         "Descripcion": "Ampliacion de nombres de columnas aceptados: municipios, pueblo, denominacion, sedes, capital, hab, censo, etc."},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Excel processor",
         "Descripcion": "Mensaje de error mejorado: muestra columnas encontradas en el Excel cuando no se reconocen"},
        {"Version": "v3.1.0", "Fecha": "2026-03-10", "Categoria": "Admin",
         "Descripcion": "Boton para descargar historial completo de versiones y mejoras en formato Excel"},
    ]
    return changelog

def show_directorio_page():
    """Página de directorio de contactos CIT"""
    st.markdown("## Directorio de Contactos")

    try:
        from modules.database_manager import DatabaseManager
        db_manager = DatabaseManager()
        entradas = db_manager.get_directorio()

        if not entradas:
            st.info("El directorio aun no tiene datos. El administrador puede cargarlo desde el Panel Admin.")
            return

        # Filtros
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            territorios = sorted(set(e['territorio'] for e in entradas if e['territorio']))
            territorio_sel = st.selectbox("Filtrar por territorio", ["Todos"] + territorios)
        with col_f2:
            busqueda = st.text_input("Buscar por nombre de CIT o persona", "")

        # Aplicar filtros
        filtradas = entradas
        if territorio_sel != "Todos":
            filtradas = [e for e in filtradas if e['territorio'] == territorio_sel]
        if busqueda:
            busqueda_lower = busqueda.lower()
            filtradas = [
                e for e in filtradas
                if busqueda_lower in e['nombre_cit'].lower()
                or busqueda_lower in e['persona_contacto'].lower()
            ]

        st.markdown(f"**{len(filtradas)} centros encontrados**")
        st.markdown("---")

        # Mostrar tarjetas por territorio
        territorio_actual = None
        for entrada in filtradas:
            if entrada['territorio'] != territorio_actual:
                territorio_actual = entrada['territorio']
                st.markdown(f"### {territorio_actual}")

            personas = [p.strip() for p in entrada['persona_contacto'].split('|') if p.strip()]
            correos = [c.strip() for c in entrada['correo_contacto'].split('|') if c.strip()]
            telefonos = [t.strip() for t in entrada['telefono'].split('|') if t.strip()]

            with st.expander(f"{entrada['nombre_cit']}", expanded=False):
                if entrada['direccion_postal']:
                    st.markdown(f"**Direccion:** {entrada['direccion_postal']}")

                if personas:
                    st.markdown("**Personas de contacto:**")
                    for i, persona in enumerate(personas):
                        correo = correos[i] if i < len(correos) else ""
                        telefono = telefonos[i] if i < len(telefonos) else ""
                        linea = f"- {persona}"
                        if correo:
                            linea += f" | {correo}"
                        if telefono:
                            linea += f" | {telefono}"
                        st.markdown(linea)
                elif entrada['correo_contacto']:
                    st.markdown(f"**Correo:** {entrada['correo_contacto']}")

    except Exception as e:
        st.error(f"Error cargando el directorio: {str(e)}")


def show_admin_page():
    """Página de administración con autenticación"""
    st.markdown("## Panel de Administración")
    
    # Verificar sesión actual
    if not check_admin_session():
        st.markdown("### Acceso Restringido")
        st.markdown("*Introduce tu código de administración*")
        
        # Verificar intentos fallidos
        if st.session_state.admin_attempts >= 3:
            st.error("Demasiados intentos fallidos. Espera 5 minutos.")
            return
        
        # Formulario de autenticación
        with st.form("admin_login"):
            codigo = st.text_input("Código de administración", type="password")
            submitted = st.form_submit_button("Acceder", type="primary")
            
            if submitted:
                # Código de administración (cambiar por uno seguro)
                ADMIN_CODE = "CIT2025"
                
                if codigo == ADMIN_CODE:
                    st.session_state.admin_authenticated = True
                    st.session_state.admin_attempts = 0
                    
                    # Establecer cookie para persistir sesión
                    set_admin_cookie()
                    
                    st.success("Acceso concedido")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.session_state.admin_attempts += 1
                    intentos_restantes = 3 - st.session_state.admin_attempts
                    st.error(f"Código incorrecto. Te quedan {intentos_restantes} intentos.")
        
        st.markdown("---")
        st.info("Tu sesión se mantendrá activa mientras navegues. Usa 'Cerrar Sesión' para salir.")
        
    else:
        # Panel de administración autenticado
        st.success(f"Sesión activa - Administrador")
        
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("Cerrar Sesión", type="secondary"):
                st.session_state.admin_authenticated = False
                
                # Limpiar cookie de sesión
                clear_admin_cookie()
                
                time.sleep(0.5)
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
        tab1, tab2, tab3, tab4 = st.tabs(["Cargar Datos CIT", "Directorio de Contactos", "Gestion BD", "Estadisticas"])
        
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
                        st.success(f"Archivo procesado: {len(excel_data['municipios'])} municipios encontrados")
                        
                        with st.expander("Vista previa"):
                            st.write(f"**CIT:** {excel_data['sede_info']['cit_principal']}")
                            st.write(f"**Sedes:** {len(excel_data['sede_info']['sedes'])}")
                            for sede in excel_data['sede_info']['sedes']:
                                st.write(f"  - {sede['nombre']} ({sede['tipo']})")
                            
                            df_preview = pd.DataFrame(excel_data['municipios'][:10])
                            st.dataframe(df_preview, use_container_width=True)
                        
                        st.markdown("---")
                        st.markdown("**Configuracion del area de influencia**")
                        
                        filtrar_por_radio = st.checkbox(
                            "Filtrar municipios por distancia a la sede",
                            value=True,
                            help="Si esta activado, solo se incluiran municipios dentro del radio indicado. Desactivalo si el Excel ya viene filtrado."
                        )
                        
                        radio_km = 30.0
                        if filtrar_por_radio:
                            radio_km = st.number_input(
                                "Radio maximo (km)",
                                min_value=5.0,
                                max_value=200.0,
                                value=30.0,
                                step=5.0,
                                help="Solo se incluiran municipios cuya sede mas cercana este dentro de este radio."
                            )
                            st.info(f"Se descartaran los municipios a mas de {radio_km:.0f} km de cualquier sede.")
                        else:
                            st.info("Todos los municipios del Excel se incluiran en el area de influencia.")
                        
                        st.markdown("---")
                        
                        if st.button("Geocodificar y Guardar", type="primary"):
                            # Geocodificar municipios con barra de progreso
                            st.markdown("**Geocodificando municipios...**")
                            progress_bar_municipios = st.progress(0)
                            status_text_municipios = st.empty()
                            
                            municipios_procesados = []
                            total_municipios = len(excel_data['municipios'])
                            
                            for i, municipio in enumerate(excel_data['municipios']):
                                progress = (i + 1) / total_municipios
                                progress_bar_municipios.progress(progress)
                                status_text_municipios.text(f"Procesando {i+1}/{total_municipios}: {municipio['nombre']}")
                                
                                coords = geocoding_service.geocode_location(municipio['nombre'])
                                if coords:
                                    municipio['coordenadas'] = coords
                                municipios_procesados.append(municipio)
                            
                            progress_bar_municipios.progress(1.0)
                            status_text_municipios.text(f"{total_municipios} municipios geocodificados")
                            
                            # Geocodificar sedes con barra de progreso
                            st.markdown("**Geocodificando sedes CIT...**")
                            progress_bar_sedes = st.progress(0)
                            status_text_sedes = st.empty()
                            
                            sedes_procesadas = []
                            total_sedes = len(excel_data['sede_info']['sedes'])
                            
                            for i, sede in enumerate(excel_data['sede_info']['sedes']):
                                progress = (i + 1) / total_sedes
                                progress_bar_sedes.progress(progress)
                                status_text_sedes.text(f"Procesando {i+1}/{total_sedes}: {sede['nombre']}")
                                
                                coords = geocoding_service.geocode_location(sede['nombre'])
                                if coords:
                                    sede['coordenadas'] = coords
                                sedes_procesadas.append(sede)
                            
                            progress_bar_sedes.progress(1.0)
                            status_text_sedes.text(f"{total_sedes} sedes geocodificadas")
                            
                            # Calcular areas de influencia con filtro de radio
                            st.markdown("**Filtrando municipios por area de influencia...**")
                            radio_filtro = radio_km if filtrar_por_radio else None
                            
                            municipios_con_area = influence_calculator.calcular_influencia(
                                municipios_procesados,
                                sedes_procesadas,
                                radio_km=radio_filtro
                            )
                            
                            # Mostrar resultado del filtrado
                            total_original = len(municipios_procesados)
                            total_incluidos = len(municipios_con_area)
                            total_descartados = total_original - total_incluidos
                            
                            if filtrar_por_radio and total_descartados > 0:
                                st.warning(f"Filtro aplicado: {total_incluidos} municipios dentro de {radio_km:.0f} km | {total_descartados} descartados por estar fuera del radio")
                            else:
                                st.success(f"{total_incluidos} municipios incluidos en el area de influencia")
                            
                            # Guardar en DB
                            st.markdown("**Guardando en base de datos...**")
                            db_manager.save_cit_data(
                                nombre_cit=excel_data['sede_info']['cit_principal'],
                                archivo_original=uploaded_file.name,
                                sedes_data=sedes_procesadas,
                                municipios_data=municipios_con_area,
                                radio_influencia=radio_km
                            )
                            
                            # INVALIDAR CACHE
                            if 'map_cache' in st.session_state:
                                st.session_state.map_cache = {}
                            st.cache_data.clear()
                            
                            st.success(f"Datos procesados y guardados correctamente ({total_incluidos} municipios)")
                            time.sleep(1)
                            st.rerun()
                
                except Exception as e:
                    st.error(f"❌ Error procesando archivo: {str(e)}")

        with tab2:
            st.markdown("### Cargar Directorio de Contactos")
            st.markdown(
                "Sube un Excel con las columnas: **Territorio**, **Nombre CIT**, "
                "**Dirección postal**, **Persona de contacto**, **Correo de contacto**, **Teléfono de la oficina**. "
                "Al subir uno nuevo reemplaza el directorio anterior por completo."
            )

            n_actual = db_manager.count_directorio()
            if n_actual > 0:
                st.info(f"Directorio actual: {n_actual} entradas")
            else:
                st.warning("El directorio esta vacio. Sube un Excel para cargarlo.")

            dir_file = st.file_uploader(
                "Selecciona el Excel del directorio",
                type=['xlsx', 'xls'],
                key="directorio_uploader"
            )

            if dir_file is not None:
                try:
                    df_dir = pd.read_excel(dir_file)

                    col_map = {
                        'Territorio': 'territorio',
                        'Nombre CIT': 'nombre_cit',
                        'Dirección postal': 'direccion_postal',
                        'Persona de contacto': 'persona_contacto',
                        'Correo de contacto': 'correo_contacto',
                        'Teléfono de la oficina ': 'telefono',
                        'Teléfono de la oficina': 'telefono',
                    }
                    df_dir = df_dir.rename(columns={k: v for k, v in col_map.items() if k in df_dir.columns})

                    columnas_necesarias = ['territorio', 'nombre_cit', 'persona_contacto', 'correo_contacto']
                    missing = [c for c in columnas_necesarias if c not in df_dir.columns]
                    if missing:
                        st.error(f"Faltan columnas en el Excel: {missing}. Columnas encontradas: {df_dir.columns.tolist()}")
                    else:
                        st.success(f"Excel cargado: {len(df_dir)} entradas")
                        st.dataframe(df_dir.head(5), use_container_width=True)

                        if st.button("Guardar Directorio", type="primary"):
                            entradas = []
                            for _, row in df_dir.iterrows():
                                entradas.append({
                                    'territorio': str(row.get('territorio', '') or ''),
                                    'nombre_cit': str(row.get('nombre_cit', '') or ''),
                                    'direccion_postal': str(row.get('direccion_postal', '') or ''),
                                    'persona_contacto': str(row.get('persona_contacto', '') or ''),
                                    'correo_contacto': str(row.get('correo_contacto', '') or ''),
                                    'telefono': str(row.get('telefono', '') or ''),
                                })
                            total = db_manager.save_directorio(entradas)
                            st.success(f"Directorio guardado correctamente: {total} entradas")
                            time.sleep(1)
                            st.rerun()

                except Exception as e:
                    st.error(f"Error procesando el Excel del directorio: {str(e)}")

        with tab3:
            st.markdown("### Gestion de Base de Datos")
            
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
                                    
                                    # INVALIDAR CACHÉ después de eliminar
                                    if 'map_cache' in st.session_state:
                                        st.session_state.map_cache = {}
                                    st.cache_data.clear()
                                    
                                    st.success(f"✅ Eliminados {deleted_count} registros")
                                    time.sleep(0.5)
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"❌ Error: {str(e)}")
                else:
                    st.info("No hay CITs en la base de datos")
            
            except Exception as e:
                st.error(f"Error accediendo a BD: {str(e)}")
        
        with tab4:
            st.markdown("### Estadisticas del Sistema")
            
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
        
        st.markdown("---")
        st.markdown("### Registro de Versiones")
        st.markdown("Descarga el historial completo de versiones, mejoras y cambios de la aplicacion.")
        
        changelog_data = generate_changelog()
        df_changelog = pd.DataFrame(changelog_data)
        
        import io
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            df_changelog.to_excel(writer, index=False, sheet_name='Historial de Versiones')
            worksheet = writer.sheets['Historial de Versiones']
            worksheet.column_dimensions['A'].width = 16
            worksheet.column_dimensions['B'].width = 14
            worksheet.column_dimensions['C'].width = 40
            worksheet.column_dimensions['D'].width = 80
        buffer.seek(0)
        
        st.download_button(
            label="Descargar Historial de Versiones (Excel)",
            data=buffer,
            file_name="CIT_Mapper_Historial_Versiones.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary"
        )
        
    except ImportError as e:
        st.error(f"Error importando módulos: {str(e)}")

def main():
    """Función principal"""
    init_session_state()
    
    # Restaurar sesión de admin desde cookie (si existe)
    get_admin_cookie()
    
    # Ocultar sidebar
    st.markdown("""
    <style>
        [data-testid="stSidebar"] {
            display: none;
        }
    </style>
    """, unsafe_allow_html=True)
    
    # Cabecera con logo y título
    render_header()
    
    # Navegación con tabs (más fluida, sin recargas)
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Inicio", "Estadísticas", "Directorio", "Exportar", "Admin"])

    with tab1:
        show_home_page()

    with tab2:
        show_estadisticas_page()

    with tab3:
        show_directorio_page()

    with tab4:
        show_exportar_page()

    with tab5:
        show_admin_page()

if __name__ == "__main__":
    main()
