# CIT Mapper - Áreas de Influencia

## Overview

CIT Mapper is a GIS web application built with Streamlit that visualizes influence areas for Technology Innovation Centers (CIT) in Spain. The application processes Excel files containing municipality data, geocodes locations automatically, and displays interactive maps showing CIT headquarters and their areas of influence based on travel time and population criteria.

## User Preferences

Preferred communication style: Simple, everyday language.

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
2. Column mapping and data extraction
3. Geocoding service queries with caching
4. Influence area calculations
5. Interactive map generation

## Key Components

### Core Modules

1. **ExcelProcessor** (`modules/excel_processor.py`)
   - Handles Excel file parsing and validation
   - Maps various column naming conventions
   - Extracts municipality and CIT headquarters data
   - Validates required data fields

2. **GeocodingService** (`modules/geocoding_service.py`)
   - Integrates with Nominatim (OpenStreetMap) API
   - Handles coordinate lookup for Spanish locations
   - Implements rate limiting to respect API constraints
   - Normalizes location names for consistent geocoding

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

5. **MapBuilder** (`modules/map_builder.py`)
   - Creates interactive Folium maps
   - Manages map layers and feature groups
   - Implements color coding for different elements
   - Handles map bounds calculation and centering

### Data Models

The application processes Excel files with the following expected structure:
- **Municipality data**: name, population, travel time, influence area status
- **CIT headquarters**: location/address information
- **Flexible column mapping**: Supports various naming conventions

## Data Flow

1. **Input Phase**: User uploads Excel file through Streamlit interface
2. **Processing Phase**: 
   - Excel data extraction and validation
   - Location geocoding with cache lookup
   - Distance and influence area calculations
3. **Visualization Phase**: 
   - Interactive map generation with Folium
   - Layer-based display of CIT data
   - Real-time map updates based on configuration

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

The architecture prioritizes simplicity, reliability, and ease of deployment while providing comprehensive GIS functionality for analyzing CIT influence areas across Spanish municipalities.