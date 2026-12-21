# Seguridad: controles implementados

| Control | Implementación | Prueba |
|---|---|---|
| Solo custodios registrados en la exportación | La cuenta existe solo tras importar; se activa con código de un solo uso | `test_activacion_solo_con_codigo_valido` |
| Contraseñas Argon2id, longitud mínima 15 sin reglas de composición | `infrastructure/security/passwords.py` | `test_activacion...` |
| TOTP obligatorio para administradores | `api/auth.py`, `security/totp.py` | `test_admin_totp...` |
| Aislamiento por custodio | Filtro obligatorio en consultas + RLS en PostgreSQL (negar por defecto) | `test_recuperacion_nunca_cruza_custodios`, `test_rls_...` |
| Bitácora de solo inserción con cadena de hashes, visible solo al admin | Triggers (SQLite) / privilegios + trigger (PostgreSQL); `application/auditar.py` | `test_admin_totp_y_auditoria...` |
| Datos no confiables (CSV y prompt injection) | `csv_sanitizer`, `rag/seguridad_datos.py`, delimitadores `<DATOS>` | `test_inyeccion_en_observaciones...` |
| CSRF, cabeceras (CSP, X-Frame-Options), cookies HttpOnly/SameSite | `api/deps.py`, `main.py` | `test_login_rechaza_sin_csrf...` |
| Límite de intentos de acceso | `security/limitador.py` | `test_bloqueo_por_intentos` |
| Firma: token de vida corta, un solo uso, OTP, SHA-256, revisión humana | `application/firmar.py` | `tests/integration/test_firma.py` |

Referencias de diseño: OWASP ASVS 5.0, NIST SP 800-63B-4, RFC 9106. No se declara certificación de cumplimiento; la lista de verificación formal se elabora en la evaluación (objetivo d).

## Límites conocidos
- El limitador de intentos es en memoria (un proceso). Con varios procesos se necesita un almacén compartido.
- La tabla `custodio` no tiene RLS: la aplicación nunca expone otros custodios a un custodio, pero un acceso SQL directo con el rol de la aplicación podría listarlos.
- La cadena de confianza de FirmaEC requiere los certificados raíz de la institución en `var/confianza/`; sin ellos el Modo A deja la firma «en revisión».
- La firma manuscrita (Modo B) no equivale jurídicamente a la firma electrónica; la aprobación es visual.
