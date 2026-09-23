# CIT Mapper — Centros de Innovación Territorial

Aplicación GIS web para visualizar los Centros de Innovación Territorial (CIT) de España, sus sedes, áreas de influencia y directorio de contactos. Desarrollada para la Oficina Técnica NODO CIT (MITECO-CIUDEN).

---

## Índice

1. [Descripción general](#descripción-general)
2. [Arquitectura del sistema](#arquitectura-del-sistema)
3. [Estructura de archivos](#estructura-de-archivos)
4. [Base de datos](#base-de-datos)
5. [API REST](#api-rest)
6. [Módulos de procesamiento](#módulos-de-procesamiento)
7. [Frontend](#frontend)
8. [Pipeline de datos](#pipeline-de-datos)
9. [Dependencias](#dependencias)
10. [Ejecución local](#ejecución-local)

---

## Descripción general

CIT Mapper es una aplicación web full-stack que permite:

- **Cargar** archivos Excel con datos de municipios por CIT y geocodificarlos automáticamente contra la API de Nominatim (OpenStreetMap).
- **Visualizar** en un mapa interactivo (Folium) todas las sedes, municipios asignados y áreas de influencia de cada CIT.
- **Consultar** estadísticas comparativas entre centros (municipios, población, sedes).
- **Gestionar** un directorio de contactos por territorio.
- **Administrar** los datos cargados (alta y baja de CIT) desde un panel protegido por contraseña.

Los datos son **acumulativos y persistentes**: cada Excel subido se agrega al mapa global sin borrar los anteriores, y todo queda almacenado en PostgreSQL.

---

## Arquitectura del sistema

```
┌─────────────────────────────────────────────────────────┐
│                        Cliente                          │
│          Navegador web — Vanilla HTML/CSS/JS            │
│  (index.html servido como SPA desde FastAPI)            │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / REST JSON
┌──────────────────────▼──────────────────────────────────┐
│                  Backend — FastAPI                       │
│              Python 3.11 · Puerto 5000                  │
│                                                         │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ExcelProcessor│ │GeocodingService│ │InfluenceCalc. │  │
│  └─────────────┘  └──────────────┘  └───────────────┘  │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ MapBuilder  │  │Geocodificador│  │DatabaseManager│  │
│  └─────────────┘  └──────────────┘  └───────────────┘  │
└──────────────────────┬──────────────────────────────────┘
                       │ SQLAlchemy ORM
┌──────────────────────▼──────────────────────────────────┐
│              PostgreSQL (Replit managed)                 │
│   Tablas: cit_data · directorio_cit                     │
└─────────────────────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────┐
│          Nominatim API (OpenStreetMap)                   │
│          Geocodificación gratuita para España            │
└─────────────────────────────────────────────────────────┘
```

**Stack tecnológico:**

| Capa | Tecnología |
|---|---|
| Backend | FastAPI 0.104 + Uvicorn |
| Base de datos | PostgreSQL 16 vía SQLAlchemy 2.0 |
| Mapas | Folium 0.20 (genera HTML Leaflet.js) |
| Geocodificación | Nominatim / OpenStreetMap (sin API key) |
| Frontend | Vanilla HTML5 / CSS3 / JavaScript (SPA) |
| Procesamiento datos | Pandas, NumPy, SciPy |
| Runtime | Python 3.11 |

---

## Estructura de archivos

```
/
├── backend/
│   ├── main.py                 # Servidor FastAPI — rutas, lógica de caché de mapa
│   ├── requirements.txt        # Dependencias Python
│   └── __init__.py
│
├── modules/                    # Módulos de procesamiento (compartidos)
│   ├── excel_processor.py      # Parseo y normalización de Excel
│   ├── geocoding_service.py    # Geocodificación con Nominatim
│   ├── influence_calculator.py # Distancias Haversine y polígonos convexos
│   ├── map_builder.py          # Construcción del mapa Folium con capas
│   └── database_manager.py     # ORM SQLAlchemy — CRUD sobre PostgreSQL
│
├── frontend/
│   └── public/
│       └── index.html          # SPA completa (HTML + CSS + JS inline)
│
├── attached_assets/            # Logo e imágenes estáticas
│   └── *.png
│
├── replit.md                   # Preferencias y notas del proyecto
├── SECURITY.md                 # Configuración segura y checklist de publicación
├── .env.example                # Variables obligatorias, sin secretos reales
└── README.md                   # Este archivo
```

---

## Base de datos

La base de datos es PostgreSQL gestionada por Replit. La conexión se obtiene de la variable de entorno `DATABASE_URL`.

### Tabla `cit_data`

Almacena cada CIT cargado desde un Excel. Los datos complejos (sedes y municipios) se guardan como columnas JSON nativas de PostgreSQL.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador autoincremental |
| `nombre_cit` | VARCHAR(255) | Nombre del centro (extraído del nombre del archivo) |
| `archivo_original` | VARCHAR(255) | Nombre del archivo Excel cargado |
| `fecha_carga` | DATETIME | Timestamp UTC de la carga |
| `activo` | BOOLEAN | `true` = visible en mapa y estadísticas |
| `sedes_data` | JSON | Array de objetos sede: `{nombre, lat, lng, tipo}` |
| `municipios_data` | JSON | Array de objetos municipio: `{nombre, poblacion, lat, lng, en_area_influencia, distancia_km, sede_asignada}` |
| `radio_influencia` | FLOAT | Radio en km usado al procesar (por defecto 30) |
| `total_municipios` | INTEGER | Total de municipios en el Excel |
| `total_sedes` | INTEGER | Número de sedes del CIT |
| `municipios_geocodificados` | INTEGER | Municipios con coordenadas obtenidas |

### Tabla `directorio_cit`

Almacena los contactos de cada CIT. Múltiples personas por CIT se guardan como valores separados por `|` dentro de cada campo de texto.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | INTEGER (PK) | Identificador autoincremental |
| `territorio` | VARCHAR(255) | Territorio o comunidad autónoma |
| `nombre_cit` | VARCHAR(255) | Nombre del centro |
| `persona_contacto` | TEXT | Nombres separados por `|` |
| `correo_contacto` | TEXT | Emails separados por `|` |
| `telefono` | VARCHAR(255) | Teléfonos separados por `|` |
| `direccion_postal` | TEXT | Dirección de la sede |
| `fecha_actualizacion` | DATETIME | Timestamp de la última carga |

### Configuración de conexión

```python
# database_manager.py
engine = create_engine(
    os.environ["DATABASE_URL"],
    pool_pre_ping=True,   # Detecta conexiones rotas (SSL drops)
    pool_recycle=300      # Recicla conexiones cada 5 minutos
)
```

### Caché de mapas en memoria

El mapa Folium se genera bajo demanda y se almacena en el diccionario `_map_cache` (en memoria del proceso) con clave `{timestamp_ultima_actualizacion}|{filtro_cit}`. Se invalida automáticamente al subir o eliminar un CIT.

---

## API REST

Todos los endpoints están definidos en `backend/main.py`. El servidor escucha en el puerto `5000`.

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Sirve el frontend SPA (`index.html`) |
| `GET` | `/map` | Devuelve el HTML del mapa Folium. Acepta `?cit=nombre` para filtrar |
| `GET` | `/api/health` | Health check `{"status": "ok"}` |
| `GET` | `/api/stats` | KPIs globales: CIT activos, sedes, municipios, última actualización |
| `GET` | `/api/cits` | Lista completa de CIT con estadísticas para la tabla de Estadísticas |
| `GET` | `/api/cit-names` | Nombres de todos los CIT activos (para el filtro del mapa) |
| `GET` | `/api/directorio` | Entradas del directorio de contactos |
| `POST` | `/api/admin/login` | Crea una sesión administrativa segura |
| `GET` | `/api/admin/session` | Comprueba la sesión y recupera el token CSRF |
| `POST` | `/api/admin/logout` | Cierra la sesión administrativa |
| `GET` | `/api/admin/cits` | Lista de CIT para el selector protegido |
| `GET` | `/api/admin/download-cit/{nombre}` | Exporta los datos de un CIT; neutraliza fórmulas |
| `POST` | `/api/admin/upload-cit` | Valida, limita y procesa un Excel `.xlsx` |
| `POST` | `/api/admin/upload-directorio` | Valida y reemplaza el directorio |
| `DELETE` | `/api/admin/cit/{nombre}` | Elimina un CIT con sesión y CSRF válidos |
| `GET` | `/_assets/logo.png` | Sirve únicamente el logo autorizado |

### Autenticación del Panel Admin

La contraseña no está en el repositorio. Se configura como hash PBKDF2 mediante `ADMIN_PASSWORD_HASH`. Tras el acceso, el servidor crea una sesión firmada HMAC de corta duración en una cookie `HttpOnly`, `Secure` y `SameSite=Strict`. Todas las rutas administrativas comprueban la sesión en el backend; las operaciones que modifican datos exigen además un token CSRF.

---

## Módulos de procesamiento

### `excel_processor.py` — ExcelProcessor

Parsea el Excel y extrae la estructura de municipios y sedes.

- **Normalización de columnas:** convierte los nombres de columna a minúsculas y los mapea a campos internos mediante un diccionario de sinónimos (`column_mappings`). Soporta más de 60 variantes de nombre en español e inglés.
- **Detección de sedes:** busca columnas de tipo `sede`, `sede_secundaria` y `sede_asignada` para construir la lista de sedes del CIT. Si no hay columna de sede, usa el nombre del archivo.
- **Nombre del CIT:** se extrae del nombre del archivo Excel. Si no empieza por "CIT", se antepone automáticamente.
- **Columna obligatoria:** `municipio` (o cualquiera de sus sinónimos). Sin ella, el procesamiento falla con un error descriptivo.

### `geocoding_service.py` — GeocodingService

Obtiene las coordenadas geográficas de municipios y sedes consultando la API REST de Nominatim.

- **Endpoint:** `https://nominatim.openstreetmap.org/search`
- **Parámetros clave:** `countrycodes=ES`, `addressdetails=1`, `limit=3`
- **Delay entre peticiones:** 0,6 segundos para respetar los límites de uso de Nominatim.
- **Caché:** antes de hacer una petición HTTP, consulta la tabla `geocode_cache`. Si las coordenadas ya existen, las devuelve directamente sin llamar a la API.
- **Selección de resultado:** cuando Nominatim devuelve varios candidatos, el servicio aplica un ranking basado en el tipo de lugar (`city` > `town` > `village` > otros) para elegir el más apropiado.
- **Normalización:** elimina acentos y caracteres especiales del nombre antes de consultar para mejorar la tasa de acierto.

### `influence_calculator.py` — InfluenceCalculator

Calcula distancias y determina qué municipios pertenecen al área de influencia.

- **Distancia Haversine:** calcula la distancia geodésica en kilómetros entre dos pares de coordenadas (lat, lng), teniendo en cuenta la curvatura terrestre (radio terrestre = 6371 km).
- **Asignación a sede:** para cada municipio, calcula la distancia a todas las sedes del CIT y lo asigna a la más cercana.
- **Filtro de radio:** si `radio_km` es distinto de `None`, solo los municipios a menos de `radio_km` km de su sede más cercana se marcan como `en_area_influencia = True`.
- **Polígono convexo:** construye el casco convexo (convex hull con SciPy) del conjunto de municipios en área más la sede, expandido un 10% para garantizar cobertura total. Con menos de 3 puntos, dibuja un círculo.

### `map_builder.py` — MapBuilder

Genera el mapa Folium con todas las capas.

- **Mapa base:** OpenStreetMap, centrado en España (40.4168, -3.7038), zoom inicial 6.
- **`prefer_canvas=True`:** mejora el rendimiento con grandes cantidades de marcadores.
- **Capas (FeatureGroup):** `Sedes CIT`, `Áreas de Influencia`, `Municipios en Área`, `Municipios fuera de Área`. Todas controlables desde el `LayerControl` del mapa.
- **Colores de sedes:** la sede principal es siempre roja (`#e74c3c`). Las sedes secundarias reciben colores de una paleta rotativa de 20 colores para diferenciar CIT entre sí.
- **Marcadores:** las sedes usan iconos SVG de edificio (principal) o casa (secundaria) embebidos como `DivIcon`. Los municipios se dibujan como `CircleMarker`.
- **Popups:** cada elemento tiene un popup HTML con información detallada (nombre, población, distancia a sede, sede asignada). Sin emojis.
- **Entrega segura:** el mapa se genera y conserva únicamente en memoria; no se escribe un HTML con datos en el repositorio.

### `database_manager.py` — DatabaseManager

Capa de acceso a datos sobre SQLAlchemy.

- **`get_active_cit_data()`**: devuelve todos los registros `CITData` con `activo=True`, desserializando el JSON de sedes y municipios.
- **`save_cit_data(data)`**: inserta o actualiza un CIT en `cit_data`. Si ya existe un registro con el mismo `nombre_cit`, lo reemplaza.
- **`delete_cit(nombre_cit)`**: marca el registro como `activo=False` (soft delete) e invalida la caché del mapa.
- **`get_database_stats()`**: agrega estadísticas: CIT activos, total sedes, total municipios, porcentaje geocodificado.
- **`get_directorio()` / `save_directorio(df)`**: CRUD completo de la tabla `directorio_cit`. La carga es destructiva (borra y reinserta).
- **`get_coordinates()` / `save_coordinates()`**: caché persistente de geocodificación en `geocode_cache` para no repetir consultas externas.
- **Pool de conexiones:** `pool_pre_ping=True` para detectar conexiones SSL caídas; `pool_recycle=300` para renovar conexiones cada 5 minutos.

---

## Frontend

El frontend es una Single Page Application escrita en Vanilla JavaScript sin frameworks ni bundler. Se sirve directamente desde FastAPI como un único archivo HTML.

**Archivo:** `frontend/public/index.html`

### Secciones (páginas)

La navegación es client-side: `setPage(name)` muestra/oculta divs con clase `.page` y actualiza el estado activo del tab.

| Página | ID DOM | Descripción |
|---|---|---|
| Inicio | `page-home` | Mapa iframe + KPIs + filtro por CIT |
| Estadísticas | `page-stats` | Tabla ordenable de CIT, rankings, paginación |
| Directorio | `page-dir` | Tarjetas de contacto por territorio, vista lista/cards |
| Admin | `page-admin` | Formulario de carga Excel, gestión y eliminación |
| Aviso legal | `page-legal` | Titularidad, condiciones de uso y responsabilidad |
| Privacidad | `page-privacy` | Datos tratados, finalidades, destinatarios y derechos |
| Cookies | `page-cookies` | Cookies técnicas utilizadas y gestión desde el navegador |

Las páginas principales disponen de rutas navegables (`/estadisticas`, `/directorio`,
`/administracion`, `/aviso-legal`, `/privacidad` y `/cookies`) y respetan la navegación
Atrás/Adelante del navegador.

### Comunicación con el backend

Todas las llamadas al backend se hacen con `fetch()` a rutas relativas. El mapa se embebe como `<iframe src="/map?cit=...">` que se recarga al cambiar el filtro.

### Sesión de administrador

El navegador nunca guarda ni reenvía la contraseña después del login. La cookie de sesión no es accesible desde JavaScript y expira automáticamente. El frontend solo conserva el token CSRF en memoria durante la pestaña abierta.

### Diseño

- CSS custom properties (variables) para colores: `--navy`, `--blue2`, `--gray*`.
- Sin frameworks CSS externos. Sin emojis en ningún texto visible.
- Diseño responsive con puntos de ajuste para escritorio, tableta y móvil. En pantallas
  pequeñas la navegación se muestra como barra inferior y la tabla de estadísticas se
  transforma en tarjetas legibles sin desplazamiento horizontal.
- Foco visible, enlace para saltar al contenido, controles con nombres accesibles y
  acordeones operables con teclado.
- Números con separador de miles mediante `toLocaleString('es-ES')`.

---

## Pipeline de datos

Flujo completo desde que el administrador sube un Excel hasta que aparece en el mapa:

```
Excel (.xlsx)
       │
       ▼
ExcelProcessor.process_file()
  · Normaliza nombres de columna
  · Detecta municipios, sedes, población
  · Extrae nombre del CIT del filename
       │
       ▼
GeocodingService.geocode_location()  [por cada municipio y sede]
  · Consulta caché local (DB)
  · Si no está: llama al geocodificador configurado respetando su límite
  · Guarda resultado en caché
       │
       ▼
InfluenceCalculator
  · Calcula distancia Haversine municipio ↔ cada sede
  · Asigna municipio a sede más cercana
  · Aplica filtro de radio (si está activo)
  · Marca en_area_influencia = True/False
       │
       ▼
DatabaseManager.save_cit_data()
  · Inserta/reemplaza registro en cit_data
  · Invalida caché de mapas (_map_cache)
       │
       ▼
MapBuilder.create_map()   [bajo demanda al cargar /map]
  · Crea mapa Folium con capas por CIT
  · Dibuja sedes, municipios, polígonos
  · Escapa los textos usados en popups
  · Almacena el HTML solo en _map_cache (memoria)
       │
       ▼
Iframe en el frontend
```

---

## Dependencias

Definidas en `backend/requirements.txt`:

```
fastapi>=0.117.1
uvicorn[standard]>=0.37.0
python-multipart>=0.0.20
requests>=2.33.0
openpyxl==3.1.5
defusedxml>=0.7.1
pandas==2.3.1
folium==0.20.0
sqlalchemy==2.0.42
psycopg2-binary==2.9.10
scipy==1.16.1
```

La lista de producción no incluye el runtime Streamlit ni lectores del formato Excel binario antiguo (`.xls`).

---

## Ejecución local

### Requisitos previos

- Python 3.11
- PostgreSQL accesible (Replit lo proporciona automáticamente; en local necesitas una instancia propia)
- Variable de entorno `DATABASE_URL` con la cadena de conexión PostgreSQL
- Variables de seguridad indicadas en `.env.example` y `SECURITY.md`

### Arrancar el servidor

```bash
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 5000
```

La aplicación queda disponible en `http://localhost:5000`.

### En Replit

El workflow **"CIT Mapper App"** ejecuta automáticamente el comando anterior. Se puede arrancar, parar y reiniciar desde el panel de Replit sin necesidad de terminal.

---

## Notas de mantenimiento

- **Añadir un nuevo CIT:** subir su Excel desde el Panel Admin. No hay límite de número de CIT.
- **Actualizar un CIT existente:** subir un nuevo Excel con el mismo nombre de archivo. El sistema reemplaza los datos anteriores del mismo CIT.
- **Cambiar la contraseña de admin:** generar un hash con `python scripts/hash_admin_password.py` y actualizar el secreto `ADMIN_PASSWORD_HASH`.
- **La caché de mapas** vive solo en memoria y se invalida al modificar los datos o reiniciar el proceso.
- **Publicación segura:** completar el checklist de `SECURITY.md`; el backend no arranca en producción si faltan secretos u hosts permitidos.

---

*Oficina Técnica NODO CIT — MITECO-CIUDEN — 2026*
