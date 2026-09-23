# Seguridad y publicación

La configuración de producción es deliberadamente **fail closed**: el servidor no arranca si faltan el secreto de sesión, la credencial administrativa o la lista de hosts permitidos.

## Secretos obligatorios en Replit

1. Generar una contraseña nueva de al menos 6 caracteres y obtener su hash con (aunque se recomienda utilizar 12 o más):

   ```bash
   python scripts/hash_admin_password.py
   ```

2. Guardar el resultado como secreto `ADMIN_PASSWORD_HASH`.
3. Crear un valor aleatorio independiente, de al menos 32 caracteres, para `SESSION_SECRET`.
4. Configurar `ALLOWED_HOSTS` con el dominio público, sin `https://`.
5. Mantener `ALLOWED_ORIGINS` vacío si frontend y API comparten dominio.
6. Mantener `DB_SSL_REQUIRE=true`.
7. Configurar `PRIVACY_POLICY_URL`, `COOKIE_POLICY_URL` y `LEGAL_NOTICE_URL` con páginas HTTPS definitivas.
8. Configurar `GEOCODING_USER_AGENT` con el nombre de la aplicación y una URL o contacto real. Si las cargas son frecuentes o grandes, usar un proveedor propio o comercial mediante `GEOCODING_API_URL`; la API pública de Nominatim no está destinada a geocodificación masiva.

La credencial que estuvo incluida en versiones anteriores debe considerarse comprometida y no debe reutilizarse.

## Directorio público

`PUBLIC_DIRECTORY_ENABLED=false` es el valor seguro por defecto. Solo debe cambiarse a `true` después de confirmar la base jurídica, informar a las personas afectadas y definir el plazo de conservación. `PUBLIC_DIRECTORY_FIELDS` limita los campos que la API puede publicar; por defecto no expone nombres personales ni direcciones postales.

## Controles implementados

- Sesión administrativa firmada con HMAC y de corta duración en cookie `HttpOnly`, `Secure` y `SameSite=Strict`.
- Token CSRF obligatorio en cargas, borrados y cierre de sesión.
- Límite de intentos de acceso y de operaciones administrativas.
- CORS desactivado por defecto y lista cerrada cuando se habilita.
- Host header validado y documentación de API deshabilitada en producción.
- Cabeceras CSP, HSTS, `nosniff`, política de referencia y permisos del navegador.
- CSP con nonce aleatorio en la interfaz principal, sin atributos JavaScript inline; dependencias CDN del mapa fijadas mediante SRI.
- Excel limitado a `.xlsx`, 8 MB, 5.000 filas, 60 columnas y 40 MB descomprimidos.
- Rechazo de fórmulas, macros, vínculos externos, objetos incrustados y archivos cifrados, con parser XML endurecido.
- Codificación HTML en el frontend y en los popups del mapa.
- Neutralización de fórmulas al exportar Excel.
- Errores genéricos para el cliente, identificador de petición y auditoría sin datos personales.
- TLS obligatorio para PostgreSQL en producción.
- Caché de geocodificación persistente en PostgreSQL para no reenviar consultas ya resueltas al proveedor externo.
- Las cargas CIT intensivas se ejecutan fuera del hilo HTTP y solo se admite una simultánea por proceso.
- Mapas generados solo en memoria, sin copias HTML persistentes.

## Acciones externas antes de publicar

- Eliminar del historial Git los Excel, mapas y cachés que ya se hubieran publicado. La eliminación de la rama actual no borra clones ni commits anteriores; coordinar una reescritura del historial y rotar cualquier dato o secreto expuesto.
- Configurar copias cifradas de PostgreSQL y comprobar una restauración.
- Aplicar rate limiting también en el proxy si se ejecutan varios procesos.
- Revisar en Replit la cookie de infraestructura `GAESA`, su finalidad, duración y atributos.
- Publicar el aviso de privacidad y la información sobre cookies con los datos reales del responsable.
- Informar de que el mapa carga teselas de OpenStreetMap y que la geocodificación administrativa consulta el proveedor configurado; ambos pueden recibir la IP y los datos técnicos de la petición.
- Ejecutar análisis de dependencias, secretos, SAST y una prueba de penetración antes del lanzamiento.

## Respuesta a incidentes

Conservar el `X-Request-ID` y los eventos `audit` para correlacionar acciones administrativas. Ante una exposición: cerrar las rutas afectadas, rotar secretos, preservar evidencias, evaluar datos personales, notificar cuando proceda y documentar las medidas correctoras.
