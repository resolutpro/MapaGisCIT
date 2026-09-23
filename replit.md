# CIT Mapper en Replit

Aplicación FastAPI con frontend HTML/CSS/JavaScript, mapas Folium y PostgreSQL. El comando de ejecución es:

```bash
cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 5000
```

## Configuración obligatoria

Antes de desplegar, crear en **Replit Secrets** todas las variables descritas en `.env.example`. En producción el servidor falla de forma segura si no existen `SESSION_SECRET`, `ADMIN_PASSWORD_HASH`, `ALLOWED_HOSTS` y los enlaces legales HTTPS.

No guardar contraseñas, Excels, directorios de contactos, cachés ni mapas exportados dentro del repositorio. La contraseña administrativa se genera con:

```bash
python scripts/hash_admin_password.py
```

El valor resultante se guarda como `ADMIN_PASSWORD_HASH`; la contraseña original no se conserva.

## Arquitectura actual

- Backend y frontend: un único servicio FastAPI en el puerto 5000.
- Base de datos: PostgreSQL mediante `DATABASE_URL`, con TLS requerido en producción.
- Administración: sesión firmada de corta duración en cookie `HttpOnly`, `Secure` y `SameSite=Strict`, más protección CSRF.
- Cargas: únicamente `.xlsx` sin macros, fórmulas, vínculos externos ni objetos incrustados; límite de 8 MB y límites internos de filas/columnas.
- Directorio: privado por defecto. Solo se publica si `PUBLIC_DIRECTORY_ENABLED=true` y únicamente con los campos permitidos.
- Mapas: se generan en memoria; no se escriben HTML con datos en el repositorio.
- Caché de geocodificación: tabla persistente `geocode_cache` en PostgreSQL; no se crean ficheros con datos en el repositorio.

## Comprobaciones antes de publicar

Seguir íntegramente `SECURITY.md`. Como mínimo:

1. Configurar los secretos y URLs reales; no dejar valores `SUSTITUIR` o `example.org`.
2. Mantener `PUBLIC_DIRECTORY_ENABLED=false` hasta completar la revisión jurídica y de privacidad.
3. Eliminar los datos ya publicados del historial Git y rotar cualquier credencial expuesta.
4. Ejecutar las pruebas y el análisis de dependencias.
5. Configurar copias de seguridad, alertas, registros y límites en el proxy/plataforma.

No debe recuperarse ni ejecutarse el antiguo script `migrate.py`: sobrescribía dependencias y recreaba la aplicación Streamlit obsoleta.
