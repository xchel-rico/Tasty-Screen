# Tasty Screen — Plan de acción (actualizado 2026-11-29)

Objetivo de la entrega: un **vertical slice funcional** desde las fuentes hasta la capa de serving. Se evalúa **correctitud, reproducibilidad, calidad de datos e integración de punta a punta**. Entrenar el detector propio (v1) no está en los criterios, pero el profesor lo espera y da puntos extra.

Meta a largo plazo: cargar **todo CinePile** (del orden de 9,400 clips) a una página que muestre los clips disponibles con su comida. Los clips se cargan por incrementos semanales (simulación de carga semanal), nunca de golpe.

Hay dos líneas de trabajo:

- **A. Ingeniería de datos:** es lo que más pesa en la nota.
- **B. Visión (modelado):** v0 (YOLO11n de COCO) y v1 (RF-DETR medium entrenado en Roboflow). La línea B ya está casi cerrada.

---

## 1. Estado actual frente a los 10 criterios

| # | Criterio | Estado | Qué falta |
|---|---|---|---|
| 1 | Docker reproducible | ✅ | Probado el 2026-11-26: `docker compose up` + DAG en modo sample. Falta agregar SeaweedFS (A6.1). |
| 2 | DAGs de Airflow por etapa | ✅ texto | El DAG `weekly_pipeline` hace bronze → silver → gold. Falta la rama visual (A6). |
| 3 | Ingesta de las fuentes | ✅ texto | Falta la tercera fuente: frames y detecciones (A6). |
| 4 | Zonas persistentes | ✅ | Esquemas `bronze`, `silver` y `gold` en Postgres. Falta el almacenamiento S3 para los frames (A6.1). |
| 5 | Reglas documentadas | ✅ | `docs/data_quality_rules.md` reescrito el 2026-11-28. Faltan las reglas visuales (A6.5). |
| 6 | Star schema poblado | ✅ texto | Corrida sample del 2026-11-28 (batch `sample_2026-11-22`): 46 foods, 50 movies, 52 scenes, 2 métodos, 92 hechos (36 MENTION, 56 DESCRIBED); 2 clips rechazados. Faltan los hechos VISUAL. |
| 7 | Queries SQL | 🟡 | Q1–Q7 leen `gold`. Q1, Q3 y Q7 salen vacías hasta tener VISUAL. Q3 tiene que comparar por `food_category` (A6.5). |
| 8 | Notebook que lee la capa SQL | ❌ | No existe. Será un mock de nuestro data artifact (A7). |
| 9 | Evidencia con muestra offline | 🟡 | El DAG corrió bien dos veces con conteos idénticos (idempotente). Falta guardar el log y capturas. |
| 10 | Deficiencias del Assignment 1 | ❌ | Falta la sección. El material ya existe (B6). |

---

## 2. Línea A — Ingeniería de datos

### Hecho (con commit en `feat/ingestion-dag`)

- **A1. Muestra offline:** `sample_data/` (54 clips de CinePile: 40 con comida, 10 de control y 4 casos raros; 46 alimentos de USDA) y `scripts/make_sample.py`, que la reconstruye solo con entradas fijadas. El diccionario usa las 11 clases del detector (`other food` agrupa fries, pan, carne y pasta; `soup` es nueva).
- **A2. Pipeline:** bronze con Python (`pipeline/ingest_cinepile.py`, `pipeline/ingest_usda.py`, `bronze.ingestion_log`); silver y gold con dbt.
- **A3. Reglas:** en los modelos de silver. Los clips rechazados quedan en `silver.rejected_clips` con su motivo.
- **A4. DAG:** `airflow/dags/weekly_pipeline.py`, con `mode = sample | full` y `clips_per_run` (200 por defecto). El batch es `<mode>_<fecha>`.
- **A5. Tests de dbt:** `schema.yml` + `dbt/tests/`.

### A6. Rama visual (siguiente gran bloque)

Decisiones tomadas (2026-11-29):

- **La laptop es el servidor.** Airflow corre en Docker en la laptop y descarga desde la IP doméstica: YouTube bloquea las IP de centros de datos, el espacio gratis en la nube no alcanza y los frames tienen copyright.
- **Cada semana entran ~200 clips nuevos**, mezclando clips con comida en el texto y clips sin comida. Son ~15,600 frames por semana (~78 por clip). Medido: 764 clips = 59,720 frames = 1.8 GB.
- **Los frames se guardan en SeaweedFS** (S3 local, sección 3) y no se borran. Cada frame se descarga una sola vez.
- **La detección es una tarea del DAG y usa la API hospedada de Roboflow** con v1. Así no hay que meter torch a la imagen de Airflow (RAM) ni esperar horas en CPU. Costo: 0.1875 créditos por 1,000 imágenes, unos **3 créditos por semana** (~12–13 al mes). Roboflow da 30 créditos al mes; quedaban ~20 el 2026-11-29.
- **Las detecciones son la tercera fuente** del pipeline, como dice el README: su salida en bruto entra a bronze y dbt la limpia en silver.
- **El modo `sample` no usa internet:** lee detecciones versionadas en `sample_data/detections/` (solo números, sin imágenes).
- **Los hechos VISUAL solo conocen la categoría**: llevan `food_category_key` y `food_key` nulo (A6.5). Q3 compara MENTION y VISUAL por categoría.

Flujo:

```text
ingest_cinepile ─┐
ingest_usda ─────┼──────────────────────────────────────────► dbt silver ─► dbt gold
                 │
silver.visual_clips ─► download_frames ─► detect_frames ─┘
(200 clips)            (SeaweedFS +        (API de Roboflow, v1 →
                        bronze.frame_files)  bronze.frame_detections)
```

- **A6.1. SeaweedFS en `compose.yaml`:** un bucket `bronze` con `frames/<video_id>/<segundo>.jpg`. El código usa `boto3`, así que cambiar de servicio es solo cambiar el endpoint.
- **A6.2. `silver.visual_clips`:** todos los clips, ordenados con el mismo hash fijo de la ingesta, mezclando clips con y sin comida en el texto. Cada corrida toma los `clips_per_run` que aún no tienen frames.
- **A6.3. `download_frames`**, basado en `vision/scripts/download_frames.py`:
  - `yt-dlp` + `ffmpeg`, un frame cada 2 s, sube los frames a SeaweedFS.
  - Reintentos en dos niveles: por clip con espera creciente (429, red) y por tarea en Airflow (`retries`, `retry_exponential_backoff`).
  - Los errores permanentes (video borrado o privado) dejan el clip como `unavailable` y no se reintentan. En el Assignment 1 fallaron 191 de 955 clips.
  - `bronze.frame_files`: clip, segundo, ruta en S3, estado.
  - Parámetro `frames_source`: `youtube` (descarga) o `local` (sube a SeaweedFS los 59,720 frames del Assignment 1 que ya existen, sin volver a descargarlos).
- **A6.4. `detect_frames`:**
  - Manda a la API de Roboflow los frames que v1 todavía no procesó.
  - Escribe `bronze.frame_detections` con el formato del handoff (`vision/README.md`): clip, segundo, clase, confianza, caja en píxeles, tamaño de imagen, `model_name`, `model_version`, `batch_id`.
  - La API key va en `.env` (`ROBOFLOW_API_KEY`), nunca en el repo.
  - En la primera corrida, medir el tiempo y los créditos gastados.
- **A6.5. dbt visual:**
  - **Seed** `detector_classes.csv`: clase del detector → `food_category`, por `model_version`.
  - **Silver** `stg_frame_detections`: aplica el umbral de `detection_methods.csv` y junta detecciones repetidas en apariciones. Regla propuesta, a versionar: misma categoría en frames con ≤ 4 s de separación (dos frames seguidos) = una aparición.
  - **Gold:** hechos VISUAL con `occurrence_count`, confianza promedio y máxima, y `first_seen_sec`. Fila `roboflow_detector, rfdetr-medium, v1` en `detection_methods.csv`, con el umbral elegido.
  - **Dimensión de categoría (decidido e implementado el 2026-11-29, sin commit; `dbt build` en modo sample: 93/93 PASS, los mismos 92 hechos; falta actualizar `docs/star_schema.png` y `sql/01_ddl_star_schema.sql`):** el detector solo da la categoría ("alcoholic drink"), no la comida concreta (Beer, Wine).
    - Nuevo seed y `dim_food_category` con las 11 categorías e `is_beverage`. `dim_food` apunta a su categoría.
    - `fact_food_reference` gana `food_category_key` (siempre lleno). `food_key` queda **nulo en VISUAL**: "no se sabe qué comida exacta es".
    - El test `not_null` de `food_key` solo aplica a MENTION y DESCRIBED.
    - Se descartaron las filas genéricas en `dim_food` ("alcoholic drink (any)"): inflaban `distinct_foods` en Q6, dejaban filas sin fdc_id ni nutrientes y mezclaban dos granos en la misma dimensión.
    - Actualizar el grano del hecho en `docs/data_dictionary.md` y en `schema.yml`.
  - **Queries:** Q3 compara por `food_category_key`. Q1, Q5 y Q7 usan la categoría. Q2 no cambia. Q6 cuenta comidas distintas solo donde se conocen y agrega una columna de categorías distintas.
  - Opcional: tablas `frame` y `frame_detection` del DDL del Project 1.
- **A6.6. Detecciones de la muestra:** de los 54 clips de `sample_data/`, 30 ya tienen frames y faltan 24 (descargarlos una vez, con permiso). Correr v1 sobre ellos y guardar `sample_data/detections/`.
- **A6.7. v0 contra v1 (opcional, puntos extra):** solo sobre la muestra. Adaptar `score_frames.py` para que guarde las cajas, correrlo en la GPU y versionar sus detecciones como otra versión de método. Permite comparar v0 y v1 en SQL.

### A7. Serving

- **Notebook** (`notebooks/`): es un **mock de nuestro data artifact** (la página de la meta a largo plazo). Lee `gold.*` con psycopg y pandas, corre 3–4 de las preguntas de negocio y hace 2–3 gráficas, mostrando lo que el producto final enseñaría.
- **Evidencia offline:** guardar el log de una corrida completa del DAG en modo `sample` y capturas.
- **Página** (meta a largo plazo): muestra los clips con su comida leyendo `gold`. Los videos se incrustan con `yt_clip_link`.

### A8. Documentación final

- Reglas visuales en `docs/data_quality_rules.md`.
- README raíz: la tercera fuente, SeaweedFS y los parámetros nuevos del DAG.
- Sección "Assignment 1 deficiencies": corregidas / pospuestas / invalidadas (B6).
- Tabla de contribuciones con valores reales.

---

## 3. Almacenamiento S3: MinIO ya no es opción (investigado 2026-11-27)

- **MinIO community:** el repositorio `minio/minio` está **archivado** (último push 2026-04-24) y la imagen `minio/minio` **ya no existe en Docker Hub**. Lo que sigue vivo es el producto comercial AIStor.
- **Alternativas activas** (imágenes actualizadas en noviembre de 2026):

| Opción | Licencia | Comentario |
|---|---|---|
| **SeaweedFS** (`chrislusf/seaweedfs`) | Apache-2.0 | **Elegido.** Maduro, muy activo, un solo contenedor con S3. |
| Garage (`dxflrs/garage`) | AGPL-3.0 | Muy ligero (~50 MB de RAM), pero la inicialización tiene más pasos y cubre menos de la API de S3. |
| RustFS (`rustfs/rustfs`) | Apache-2.0 | El más parecido a MinIO, con consola web. Es más joven. |
| `pgsty/minio` | AGPL-3.0 | Fork de MinIO. Última imagen de agosto de 2026. |

Para la presentación: "usamos almacenamiento S3-compatible local (SeaweedFS) porque MinIO community fue archivado en 2026".

---

## 4. Línea B — Visión

Hecho (con commit en `feat/frame-colador`, 4f1528f):

- Los 5 scripts en `vision/scripts/`: `make_selected_clips.py`, `download_frames.py`, `score_frames.py`, `select_frames.py`, `make_prelabels.py`.
- `docs/frame_dataset.md` y `vision/README.md` actualizados.
- Anotación en Roboflow con 11 clases.
- **v1:** `food-annotations-1-rfdetr-medium-t1`, dataset del 2026-11-29. Test: mAP@50 24.0 %, precisión 31.1 %, recall 32.7 %, F1 24.9 %.
  - Reconoce las clases con ejemplos (pizza, cake-dessert, fruit, other food, hot drink, soft drink-bottle).
  - Confunde las tres bebidas entre sí; alcoholic drink es la más perdida (18 objetos).
  - burger-sandwich, hot dog, salad-vegetables y soup casi no tienen ejemplos en el test.
  - Ninguna query necesita distinguir alcohol de refresco, así que no se reentrena.

Pendiente:

- **B8. Revisar ~10 falsos positivos de soft drink-bottle y hot drink** en Roboflow: si son botellas o tazas reales sin anotar, es ruido de anotación. Importa para Q7.
- **B9. Elegir el umbral de confianza de v1** en validación (va en `detection_methods.csv`).
- **B6. Material para la sección de deficiencias del Assignment 1:**
  - **Invalidado:** la selección de clips por palabras. Medido: 49 % de los clips "con comida" no tienen ningún frame ≥ 0.40.
  - **Corregido:** los lotes sin negativos; los frames repartidos parejo (~5–10 % con comida contra ~65 % ahora); la regla de envases a la mitad; el corte de 20 s.
  - **Pospuesto / limitación:** las clases raras de v1 (burger, hot dog, salad, soup) y la confusión entre bebidas.
- `selected_clips.csv` y `manifest.csv` no se versionan por ahora (decidido 2026-11-29).

---

## 5. Prioridad sugerida

1. ~~Juntar las ramas~~: hecho el 2026-11-29 (merge de `feat/frame-colador` en `feat/ingestion-dag`).
2. **A6.4 + A6.6:** `detect_frames` con la API y las detecciones de la muestra. Antes: B9 (umbral).
3. **A6.5:** dbt visual. Con esto Q1, Q3 y Q7 dejan de salir vacías y el modo sample queda de punta a punta.
4. **A7:** notebook y evidencia offline.
5. **A6.1–A6.3:** SeaweedFS, `silver.visual_clips` y `download_frames` para el modo `full` semanal.
6. **A8 + B6 + B8:** documentación final. A6.7 si queda tiempo.

---

## 6. Reglas y restricciones de trabajo

- **Solo Xchel hace commits**, y solo cuando ya no hay dudas. Trabajar en ramas locales y no hacer push.
- **Scripts cortos y explicables.** Xchel tiene que poder defender cada línea frente al profesor.
- **RAM:** con 14 GB, Docker Desktop + navegador + GPU congelaron la laptop. Cerrar Docker cuando se use la GPU, o limitar su memoria. Cada servicio nuevo (SeaweedFS) suma RAM.
- **Nunca subir a GitHub** frames, videos, pesos de modelos, exports de Roboflow con imágenes ni la API key. Las detecciones (números) sí se pueden subir.
- **Descargas:** pedir permiso antes de descargar cualquier cosa nueva.

---

## 7. Ramas

Todo el trabajo sigue en **`feat/ingestion-dag`**, sin rama nueva. Ya tiene el pipeline de texto y, desde el merge del 2026-11-29 (2e84940), los scripts de visión de `feat/frame-colador`. La rama visual (A6) se hace ahí mismo.

| Rama | Estado |
|---|---|
| `feat/ingestion-dag` | Rama de trabajo: pipeline completo + visión. |
| `feat/frame-colador` | Ya está dentro de `feat/ingestion-dag`; se puede borrar. |
| `main` | Sin cambios. Recibe el trabajo con un pull request cuando esté listo. |

`docs/action_plan.md` (este archivo) son notas de trabajo y no tiene commit.

---

## 8. Rutas clave

| Qué | Dónde |
|---|---|
| Repo | `~/Tasty-Screen` |
| Material del Assignment 1, scripts y frames | `~/Documentos/5to año INSA/OT7 Data Engeneering/Tasty Screen/` |
| Frames (59,720 de 764 clips, 1.8 GB) | `…/Tasty Screen/scripts/data/frames/<video_id>/` |
| Lotes | `…/Tasty Screen/scripts/annotation_v3/` y `annotation_v3_prelabels/` |
| Entorno con GPU | `~/Tasty-Screen/vision/.venv` (torch 2.14.1+cu130) |
| Caché de CinePile | `~/.cache/huggingface/hub/datasets--tomg-group-umd--cinepile/` |
| v1 | Roboflow, workspace `tastyscreen`, modelo `food-annotations-1-rfdetr-medium-t1` |
