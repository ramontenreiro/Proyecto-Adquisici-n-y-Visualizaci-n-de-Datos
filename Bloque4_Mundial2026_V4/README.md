# Bloque 4 · Mundial 2026 · V4

**Autores:** Ramon Tenreiro Arias y Javier Ruiz Anguera de Sojo  
**Asignatura:** Adquisición y visualización de datos · IMAT · Comillas ICAI

## Objetivos

Esta versión está diseñada para funcionar con servicios gratuitos:

- **football-data.org (free tier):** obtiene los clubes de Premier League, La Liga, Bundesliga, Serie A y Ligue 1.
- **Wikidata API (gratuita y sin clave):** completa las fechas de nacimiento porque los endpoints de plantillas detalladas de las APIs de fútbol pueden requerir planes de pago.
- **OpenStreetMap / Nominatim:** geocodifica los 16 estadios.

El código documenta expresamente el fallback para que quede clara la procedencia de los datos.

## Archivos

- `Bloque4_Ramon_Tenreiro_Javier_Ruiz.py`
- `partidosWC26.xlsx`
- `jugadoresWC26.xlsx`
- `estadiosWC26.xlsx`
- `requirements.txt`
- `.env.example`
- `.gitignore`
- `GUIA_GIT.md`

Durante la ejecución se generan:
- `jugadoresWC26_enriquecido.xlsx`
- `cache/fechas_nacimiento_wikidata.csv`
- `cache/clubes_grandes_ligas_football_data.csv`
- `cache/estadios_geocodificados.csv`

## Token gratuito

Crear `.env`:

```text
FOOTBALL_DATA_TOKEN=TU_TOKEN
```

No subir `.env` a GitHub.

## Instalación

```bash
python -m pip install -r requirements.txt
```

## Ejecución

```bash
streamlit run Bloque4_Ramon_Tenreiro_Javier_Ruiz.py
```

## Orden de uso

1. Pulsar **Actualizar datos gratuitos**.
2. Esperar a que termine la recuperación y almacenamiento en caché.
3. Pulsar **Preparar y geocodificar estadios** si todavía no existe caché de coordenadas.
4. Revisar las tres pestañas:
   - Fecha de nacimiento.
   - Cinco grandes ligas.
   - Estadios y mapa.

Las siguientes ejecuciones reutilizan la caché, por lo que no es necesario volver a consultar todas las fuentes.

## Nota metodológica sobre las fechas

El enunciado pide analizar la fecha de nacimiento de los jugadores del Mundial mediante datos web. Los endpoints de plantillas detalladas de las APIs de fútbol pueden estar restringidos por plan. Para evitar contratar un plan de pago, el script conserva `football-data.org` para la parte de ligas y usa Wikidata como API pública de respaldo para `fecha_nacimiento`. El dashboard muestra la cobertura alcanzada y lista explícitamente cualquier jugador sin fecha disponible.
