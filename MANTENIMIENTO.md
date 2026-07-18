# Registro de Mantenimiento — Cancionero Inteligente

Documento de seguimiento del mantenimiento del software, estructurado según
**ISO/IEC 14764** (Mantenimiento del Software). Cada entrada registra el
hallazgo, su análisis, el tipo de mantenimiento aplicado y el commit que lo
implementa.

- **Software:** Cancionero Inteligente (Flask + Spotify Web API + ChromaDB)
- **Repositorio original:** https://github.com/Barbara280801/cancionero-inteligente
- **Rama de mantenimiento:** `fix/config-y-credenciales`
- **Fecha de intervención:** 18 de julio de 2026

---

## 1. Clasificación según ISO/IEC 14764

| Tipo | Definición | Nº de hallazgos |
|---|---|---|
| Correctivo | Corrección de defectos detectados | 4 |
| Adaptativo | Adaptación a cambios del entorno externo | 2 |
| Perfectivo | Mejora de rendimiento o mantenibilidad | 2 |
| Preventivo | Corrección de defectos latentes antes de que se manifiesten | 2 |

---

## 2. Registro de modificaciones

### M-01 · Credenciales expuestas en el código fuente

- **Tipo:** Preventivo + Correctivo
- **Hallazgo:** `config.py` incluía el `client_id` y el `client_secret` de
  Spotify como valores por defecto, en un repositorio público.
- **Análisis:** Cualquiera con acceso al repositorio podía usar las
  credenciales de la aplicación. Riesgo de seguridad.
- **Modificación:** Las credenciales se leen de variables de entorno mediante
  `python-dotenv`; se añade `.env.example` como plantilla y `.env` al
  `.gitignore`.
- **Commit:** `590c950`
- **Riesgo residual:** Las credenciales originales siguen en el historial de
  git (commit `52c5951`). Su anulación requiere rotarlas desde el dashboard de
  Spotify, acción que corresponde a la propietaria de la aplicación.

### M-02 · Ausencia de `requirements.txt`

- **Tipo:** Correctivo
- **Hallazgo:** El manual de instalación indica ejecutar
  `pip install -r requirements.txt`, pero el archivo no existía en el repositorio.
- **Análisis:** La instalación descrita en el manual era irreproducible.
- **Modificación:** Se generó el archivo a partir de los imports del proyecto,
  con versiones fijadas.
- **Commit:** `590c950`

### M-03 · Token de acceso revocado versionado en el repositorio

- **Tipo:** Correctivo
- **Hallazgo:** El archivo `.cache` de Spotipy estaba incluido en el commit
  inicial, con un refresh token ya revocado.
- **Análisis:** `get_access_token()` lee la caché antes de canjear el código de
  autorización nuevo. Al intentar refrescar el token caducado, la API devolvía
  `invalid_grant` y el flujo OAuth fallaba antes de completarse.
- **Modificación:** Se eliminó el archivo del control de versiones y se añadió
  al `.gitignore`.
- **Commit:** `590c950`

### M-04 · Restricción de la lista blanca en modo Development

- **Tipo:** Correctivo (rediseño de la estrategia de autenticación)
- **Hallazgo:** La API devolvía `403 The user is not registered for this
  application` a cualquier usuario que no fuera el propietario de la aplicación.
- **Análisis:** La aplicación solicitaba los scopes `user-read-private` y
  `user-read-email` mediante el flujo de Authorization Code, pero **no utiliza
  ningún dato personal**: solo consulta el endpoint de búsqueda. Al pedir un
  token de usuario, Spotify aplica el límite de 25 cuentas autorizadas propio
  del modo Development.
- **Modificación:** Migración al flujo **Client Credentials**. La aplicación se
  autentica contra sí misma, sin usuario. Se eliminaron la ruta de callback,
  el botón de inicio de sesión y las funciones `get_authorize_url`,
  `get_token_from_code` y `get_token_valid`.
- **Commit:** `f9121ce`
- **Efecto:** La aplicación es utilizable por cualquier persona sin cuenta de
  Spotify ni inicio de sesión.

### M-05 · Desplazamiento de paginación fuera de rango

- **Tipo:** Correctivo
- **Hallazgo:** Las búsquedas devolvían resultados vacíos de forma intermitente.
- **Análisis:** `search_tracks` fijaba `offset = random.randint(0, 1000)`, pero
  una búsqueda por género devuelve como máximo ~100 resultados. El
  desplazamiento superaba el total disponible en la mayoría de las ejecuciones
  y la API devolvía una lista vacía.
- **Modificación:** Se consulta primero el total de resultados y el
  desplazamiento se sortea dentro del rango válido.
- **Commit:** `f9121ce`

### M-06 · Retirada del campo `preview_url` por parte de Spotify

- **Tipo:** Adaptativo
- **Hallazgo:** `KeyError: 'preview_url'` al procesar los resultados.
- **Análisis:** Spotify dejó de exponer las URL de vista previa a las
  aplicaciones creadas con posterioridad a noviembre de 2024. El campo ya no
  aparece en la respuesta. Cambio en el entorno externo, ajeno al software.
- **Modificación:** El campo se lee con `.get()` y la plantilla condiciona el
  reproductor a su existencia.
- **Commit:** `f9121ce`

### M-07 · Retirada del endpoint `available-genre-seeds`

- **Tipo:** Adaptativo
- **Hallazgo:** `GET /v1/recommendations/available-genre-seeds` devuelve 404.
- **Análisis:** Endpoint retirado por Spotify en la misma revisión de la API.
  La función tenía un respaldo de solo tres géneros, lo que degradaba
  severamente la funcionalidad.
- **Modificación:** Lista fija de 28 géneros, verificados uno a uno contra el
  endpoint de búsqueda. Se descartaron `reggaeton` y `bachata` por no ser
  etiquetas reconocidas por la API.
- **Commit:** `f9121ce`

### M-08 · Fallo de codificación en consola Windows

- **Tipo:** Correctivo
- **Hallazgo:** `UnicodeEncodeError` al buscar géneros con resultados
  acentuados, devolviendo error HTTP 500.
- **Análisis:** `routes.py` imprimía cada canción con
  `json.dumps(..., ensure_ascii=False)`. La consola de Windows usa cp1252 y no
  puede codificar los caracteres resultantes; la excepción se propagaba hasta
  la petición.
- **Modificación:** Eliminación de las sentencias de depuración.
- **Commit:** `f9121ce`

### M-09 · Rediseño de la interfaz de usuario

- **Tipo:** Perfectivo
- **Hallazgo:** La interfaz consistía en Bootstrap sin personalizar, con dos
  bloques `<style>` contradictorios, sin identidad visual, sin realimentación
  durante la espera y sin aprovechar las carátulas devueltas por la API.
- **Análisis:** Usabilidad insuficiente para su presentación como producto.
- **Modificación:** Rediseño completo con estilo neo-brutalista: selección por
  chips en lugar de desplegables, codificación cromática por emoción, rejilla
  de carátulas, esqueletos de carga durante la búsqueda, estado vacío
  explícito y diseño adaptable. Se eliminó la dependencia del CDN de Bootstrap:
  la aplicación ya no realiza peticiones a servidores externos para su interfaz.
- **Commit:** rediseño de interfaz neo-brutalista

### M-10 · Unificación de plantillas

- **Tipo:** Perfectivo
- **Hallazgo:** `buscar.html` y `seleccionar.html` duplicaban estructura y el
  flujo obligaba a cambiar de página para ver resultados.
- **Análisis:** Duplicidad innecesaria; la selección se perdía tras cada
  búsqueda.
- **Modificación:** Una única plantilla que conserva la selección y muestra los
  resultados a continuación del formulario. `buscar.html` queda retirado.
- **Commit:** rediseño de interfaz neo-brutalista

---

## 3. Verificación realizada

| Prueba | Resultado |
|---|---|
| Obtención de token de aplicación | Correcto |
| Búsqueda en los 28 géneros del catálogo | 28/28 con resultados |
| Flujo completo en navegador (selección → búsqueda → resultados) | Correcto |
| Conservación de la selección tras la búsqueda | Correcto |
| Ausencia de peticiones a servidores externos en la interfaz | Verificado |
| Renderizado del estado de carga | Verificado |

---

## 4. Pendientes

- Rotación de las credenciales expuestas en el historial (requiere acción de la
  propietaria del repositorio).
- Los reproductores de vista previa no volverán a estar disponibles: Spotify no
  los ofrece a las aplicaciones nuevas.
- El modo Development impone un límite de peticiones compartido. Para uso con
  tráfico real sería necesario solicitar Extended Quota Mode.
- Ausencia de pruebas automatizadas. Toda la verificación es manual.
- `chromadb` figura como dependencia pero el módulo no se utiliza en el código
  actual; procede evaluar su retirada o su integración efectiva.
