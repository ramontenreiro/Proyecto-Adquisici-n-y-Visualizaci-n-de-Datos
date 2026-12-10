# Guía Git · Bloque 4

El repositorio final debe mostrar trabajo colaborativo real.

## Ramas propuestas

```text
main
ramon-api-datos
javier-osm-dashboard
```

### Ramon

```bash
git checkout -b ramon-api-datos
git add .
git commit -m "Añade adquisición gratuita de fechas y análisis de grandes ligas"
git push -u origin ramon-api-datos
```

### Javier

```bash
git checkout main
git pull
git checkout -b javier-osm-dashboard
git add .
git commit -m "Añade geocodificación OSM y dashboard de estadios"
git push -u origin javier-osm-dashboard
```

Después crear Pull Requests y fusionar ambas ramas a `main`.

## Importante

- `.env` no se sube.
- `cache/` no se sube.
- Sí se sube `.env.example`.
- El repositorio debe contener también los entregables/código de los bloques anteriores y documentación.
