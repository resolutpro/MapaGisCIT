# CIT Mapper - Centros de Innovación Territorial

## Overview

CIT Mapper is a GIS web application that visualizes influence areas for Territorial Innovation Centers (CIT) in Spain. It uses a FastAPI backend (Python) serving a modern HTML/CSS/JS frontend. The app processes Excel files, geocodes locations, and displays interactive Folium maps with CIT headquarters and areas of influence.

## Architecture (Updated 2026-03-23)

- **Backend**: FastAPI (`backend/main.py`) running on port 5000
- **Frontend**: Vanilla HTML/CSS/JS (`frontend/public/index.html`) - single-page app served by FastAPI
- **Map**: Folium HTML served at `/map` route, embedded as iframe in frontend
- **Database**: PostgreSQL via SQLAlchemy (DatabaseManager)
- **Workflow command**: `cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 5000`
- `app.py` (Streamlit) kept as backup but not used in production

## User Preferences

Preferred communication style: Simple, everyday language.
File handling preferences: Support for complex Excel structures with multiple CIT sites per province.
Geocoding accuracy: Enhanced precision for Spanish locations with improved filtering.
Mapping requirements: Multiple sites per CIT with proximity-based area calculations.

## Recent Updates - 2026-03-10

### Filtro Automático por Distancia:
- Nuevo filtro configurable por radio (por defecto 30 km) al subir Excel
- Los municipios fuera del radio de cualquier sede se descartan automáticamente
- Checkbox para activar/desactivar el filtro (compatible con Excels ya filtrados)
- Radio configurable entre 5 y 200 km con pasos de 5 km
- Resumen visual: municipios incluidos vs descartados tras el filtrado
- Método `calcular_influencia` acepta parámetro `radio_km` (None = sin filtro)

### Barras de Progreso en Geocodificación:
- Barra de progreso visual para municipios y sedes
- Texto de estado mostrando qué ubicación se está procesando
- Delay reducido de 1.0s a 0.6s (40% más rápido)

### Sesión Admin Persistente:
- Login/logout simple con cookies del navegador
- Sesión se mantiene al recargar la página y navegar entre pestañas
- Sin expiración automática, solo logout manual
- Cookie eliminada al cerrar sesión

### Corrección de Eliminación de CIT:
- Invalidación de caché al eliminar un CIT desde el panel admin
- El mapa y estadísticas se actualizan correctamente tras eliminación

## Recent Updates - 2025-10-14

### Optimización de Rendimiento y UX:
**✅ Mapa en Home con Carga Rápida (< 1 segundo):**
- Sistema de caché inteligente usando `st.cache_data` para datos DB
- Caché de mapa Folium en `st.session_state` con key de timestamp
- Primera carga: ~141ms, recargas: ~586ms (94% más rápido)
- Invalidación automática al subir nuevos Excel

**✅ Home Page Rediseñada:**
- Mapa visible directamente sin navegación adicional
- KPIs compactos en una fila (4 métricas principales)
- Estadísticas detalladas expandibles/colapsables
- Botones de acción integrados: Descargar HTML, Ver Estadísticas, Panel Admin

**✅ Mejoras Técnicas:**
- `DatabaseManager.get_active_cit_data()` con caché TTL 1 hora
- Limpieza de caché en `st.session_state.map_cache` al guardar datos
- `show_cached_map()` con ruta rápida/lenta automática
- `show_data_summary()` con historial de últimas 5 cargas

## Recent Updates - 2025-01-31

### Diseño Simplificado para Usuario Final:
**✅ Interfaz Renovada:**
- Nuevo título "Mapa CIT" con diseño elegante y gradiente colorido
- Vista principal simplificada sin menús complejos para usuario final
- Cards de estadísticas con diseño atractivo y colores distintivos
- Sidebar colapsado por defecto para maximizar espacio del mapa

**✅ Experiencia de Usuario Mejorada:**
- Mapa principal más grande (1400x700px) con marco decorativo
- Panel de administración separado y accesible solo cuando es necesario
- Información compacta de cada CIT mostrada debajo del mapa
- Navegación intuitiva entre vista principal y panel administrativo

**✅ Terminología Corregida:**
- Actualización completa a "Centros de Innovación Territorial" (no Tecnológica)
- Consistencia en todos los textos y títulos de la aplicación

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit-based web application
- **UI Components**: 
  - File upload interface for Excel files
  - Interactive sidebar for configuration parameters
  - Main display area for map visualization
  - Session state management for data persistence

### Backend Architecture
- **Modular Design**: Component-based architecture with separate modules for distinct functionalities
- **Processing Pipeline**: Excel → Geocoding → Analysis → Visualization
- **Caching System**: JSON-based coordinate caching to minimize API calls

### Data Processing Flow
1. Excel file upload and validation
2. Enhanced column mapping with multiple site detection
3. Multi-site geocoding service queries with improved accuracy
4. Proximity-based influence area calculations to nearest site
5. Interactive map generation with multiple site support

## Key Components

### Core Modules

1. **ExcelProcessor** (`modules/excel_processor.py`) - UPDATED 2025-01-31
   - Enhanced Excel file parsing with multi-site support
   - Extended column mapping for CIT principal and secondary sites
   - Intelligent extraction of multiple headquarters per CIT
   - Flexible validation for complex data structures

2. **GeocodingService** (`modules/geocoding_service.py`) - ENHANCED 2025-01-31
   - Advanced Nominatim integration with multi-result analysis
   - Intelligent Spanish location filtering and ranking
   - Enhanced result selection based on place type priority
   - Improved location name normalization for better accuracy

3. **CacheManager** (`modules/cache_manager.py`)
   - JSON-based persistent caching system
   - Stores geocoded coordinates to reduce API calls
   - Handles cache file creation and management
   - Provides coordinate lookup and storage methods

4. **InfluenceCalculator** (`modules/influence_calculator.py`)
   - Implements Haversine formula for distance calculations
   - Determines municipality inclusion in influence areas
   - Supports configurable radius parameters
   - Provides geographic analysis utilities

5. **MapBuilder** (`modules/map_builder.py`) - UPDATED 2025-01-31
   - Multi-site Folium map generation
   - Enhanced layer management for multiple CIT sites
   - Differentiated markers for principal vs secondary sites
   - Improved popup information with site proximity data

### Data Models - UPDATED 2025-01-31

Enhanced Excel structure support:
- **Municipality data**: name, population, travel time, influence area status
- **CIT principal**: province/region identification
- **Multiple CIT sites**: primary and secondary locations per CIT
- **Proximity calculations**: distance to nearest site for each municipality
- **Flexible column mapping**: Extended support for Spanish naming conventions

## Data Flow - ENHANCED 2025-01-31

1. **Input Phase**: User uploads Excel file through Streamlit interface
2. **Processing Phase**: 
   - Multi-site Excel data extraction and validation
   - Enhanced geocoding with Spanish location prioritization
   - Proximity-based influence area calculations to nearest CIT site
   - Municipality assignment to closest available site
3. **Visualization Phase**: 
   - Multi-site interactive map generation with Folium
   - Differentiated display for primary/secondary CIT locations
   - Enhanced popups with proximity and site information

## External Dependencies

### APIs and Services
- **Nominatim (OpenStreetMap)**: Free geocoding service for Spanish locations
- **Rate Limiting**: 1-second delays between requests to respect API limits
- **Country Filtering**: Searches limited to Spain ('ES' country code)

### Python Libraries
- **Streamlit**: Web application framework
- **Folium**: Interactive map generation
- **Pandas**: Excel file processing and data manipulation
- **Requests**: HTTP client for geocoding API calls
- **NumPy**: Mathematical calculations for geographic analysis

### File Dependencies
- **Cache Storage**: JSON-based coordinate cache in `cache/` directory
- **Excel Input**: User-uploaded files with municipality and CIT data

## Deployment Strategy

### Replit Compatibility
- **No Database Required**: File-based caching system
- **Minimal External Dependencies**: Uses free APIs and standard Python libraries
- **Session Management**: Streamlit session state for data persistence
- **Resource Efficient**: Caching reduces API calls and improves performance

### Configuration Management
- **Environment Agnostic**: No environment variables required
- **User-Configurable**: Influence radius adjustable through UI
- **Automatic Setup**: Cache directory creation and file initialization

### Performance Considerations
- **Coordinate Caching**: Persistent storage to minimize geocoding requests
- **Lazy Loading**: On-demand processing of map components
- **Memory Management**: Session state cleanup and data structure optimization

## Recent Changes - 2025-01-31

### Major Enhancements Implemented:

**✅ Multi-Site CIT Support:**
- Excel processor now detects and handles multiple sites per CIT
- Support for primary and secondary CIT locations
- Enhanced column mapping for complex data structures

**✅ Improved Geocoding Accuracy:**
- Advanced result ranking system for Spanish locations
- Multi-result analysis with place type prioritization
- Better location name normalization and filtering

**✅ Proximity-Based Area Calculations:**
- Distance calculations to nearest CIT site
- Flexible influence criteria (distance OR population)
- Municipality assignment to closest available site

**✅ Enhanced Map Visualization:**
- Differentiated markers for primary vs secondary sites
- Multiple areas of influence per CIT
- Improved popup information with site proximity data

**✅ Flexible Criteria Adjustments:**
- Increased radius tolerance for large provinces (1.5x factor)
- Raised population threshold to 10,000 for better coverage
- Support for complex provincial structures like Badajoz

**✅ Database Integration - 2025-01-31:**
- PostgreSQL database for persistent storage of CIT data
- Progressive map updates - each Excel upload adds to the cumulative map
- Elimination of automatic radius/population criteria - user defines areas via Excel
- Historic data management with activate/deactivate functionality
- Real-time statistics and data management interface

**✅ Simplified Processing Logic:**
- All municipalities in Excel are automatically included in influence areas
- No automatic filtering by distance or population criteria
- User-defined areas of influence through Excel municipality lists
- Enhanced geocoding precision for better coordinate accuracy

**✅ Smart Area Coverage - 2025-01-31:**
- Automatic radius adjustment to include ALL municipalities from Excel files
- 20% safety margin added to ensure complete coverage
- Visual feedback showing adjusted radius vs original
- Municipalities are never left outside their defined influence area

**✅ Data Management Enhancement - 2025-01-31:**
- Complete Excel/CIT deletion functionality with database cleanup
- New management interface for removing uploaded data
- Protection against orphaned data in database
- One-click removal of all data for any CIT

The architecture now supports complex CIT structures with database persistence, progressive data accumulation, intelligent area coverage, comprehensive data management, and user-controlled area definitions while maintaining simplicity, reliability, and comprehensive GIS functionality for analyzing territorial influence across Spanish municipalities.