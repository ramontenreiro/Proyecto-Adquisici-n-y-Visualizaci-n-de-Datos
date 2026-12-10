# -*- coding: utf-8 -*-
"""
BLOQUE 4 - ADQUISICIÓN Y VISUALIZACIÓN DE DATOS
Grado IMAT · Comillas ICAI · Curso 2026/2027

Autores:
    - Ramon Tenreiro Arias
    - Javier Ruiz Anguera de Sojo

Ejecución:
    streamlit run Bloque4_Ramon_Tenreiro_Javier_Ruiz.py

Archivos necesarios:
    - partidosWC26.xlsx
    - jugadoresWC26.xlsx (también admite jugadoresWC2026.xlsx)

Credencial gratuita:
    Crear un archivo .env (NO subirlo a GitHub) con:
    FOOTBALL_DATA_TOKEN=tu_token

Fuentes:
    - football-data.org: clubes de las cinco grandes ligas.
    - Wikidata API: fecha de nacimiento de los jugadores cuando la API de fútbol
      no permite acceder gratuitamente al detalle de plantillas.
    - OpenStreetMap / Nominatim: latitud y longitud de estadios.

La aplicación guarda resultados en ./cache para evitar repetir consultas.
"""

from __future__ import annotations

import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import get_close_matches
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ============================================================
# CONFIGURACIÓN
# ============================================================

AUTORES = "Ramon Tenreiro Arias · Javier Ruiz Anguera de Sojo"

FD_BASE = "https://api.football-data.org/v4"
BIG5 = {
    "Premier League": "PL",
    "La Liga": "PD",
    "Bundesliga": "BL1",
    "Serie A": "SA",
    "Ligue 1": "FL1",
}

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / "cache"
CACHE_DIR.mkdir(exist_ok=True)

CACHE_FECHAS = CACHE_DIR / "fechas_nacimiento_wikidata.csv"
CACHE_CLUBES_BIG5 = CACHE_DIR / "clubes_grandes_ligas_football_data.csv"
CACHE_ESTADIOS = CACHE_DIR / "estadios_geocodificados.csv"
EXCEL_ESTADIOS = ROOT / "estadiosWC26.xlsx"
EXCEL_ENRIQUECIDO = ROOT / "jugadoresWC26_enriquecido.xlsx"


# ============================================================
# UTILIDADES GENERALES
# ============================================================

def buscar_archivo(*nombres: str) -> Path:
    candidatos = []
    for nombre in nombres:
        candidatos += [
            ROOT / nombre,
            ROOT / "datos" / nombre,
            Path.cwd() / nombre,
            Path.cwd() / "datos" / nombre,
        ]
    for ruta in candidatos:
        if ruta.exists():
            return ruta
    raise FileNotFoundError(
        "No se encuentra ninguno de estos archivos: " + ", ".join(nombres)
    )


def normalizar_texto(valor) -> str:
    if pd.isna(valor):
        return ""
    texto = str(valor).strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9 ]+", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()

    alias = {
        "psg": "paris saint germain",
        "paris sg": "paris saint germain",
        "paris saint germain fc": "paris saint germain",
        "man utd": "manchester united",
        "man united": "manchester united",
        "manchester united fc": "manchester united",
        "man city": "manchester city",
        "manchester city fc": "manchester city",
        "fc bayern munchen": "bayern munich",
        "bayern munchen": "bayern munich",
        "bayern munich": "bayern munich",
        "club atletico de madrid": "atletico madrid",
        "atletico de madrid": "atletico madrid",
        "fc internazionale milano": "inter",
        "internazionale": "inter",
        "inter milan": "inter",
        "ac milan": "milan",
        "real betis balompie": "real betis",
    }
    return alias.get(texto, texto)


def nombre_busqueda_wikidata(nombre: str) -> str:
    """
    Limpia algunos nombres duplicados/anómalos del Excel para mejorar la búsqueda.
    No altera el DataFrame original.
    """
    if pd.isna(nombre):
        return ""
    s = str(nombre).strip()
    tokens = s.split()

    # Eliminar repeticiones consecutivas: "Diogo Diogo Costa" -> "Diogo Costa".
    limpios = []
    for t in tokens:
        if not limpios or normalizar_texto(t) != normalizar_texto(limpios[-1]):
            limpios.append(t)

    s = " ".join(limpios)

    # Casos de nombre largo: conservar también una forma manejable.
    if len(s.split()) > 5:
        s = " ".join(s.split()[-4:])

    return s.strip()


# ============================================================
# 1. FOOTBALL-DATA.ORG - CINCO GRANDES LIGAS (GRATUITO)
# ============================================================

def crear_sesion_fd(token: str) -> requests.Session:
    sesion = requests.Session()
    sesion.headers.update({
        "X-Auth-Token": token,
        "Accept": "application/json",
        "User-Agent": "imat-comillas-mundial2026/1.0",
    })
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )
    sesion.mount("https://", HTTPAdapter(max_retries=retry))
    return sesion


def fd_get(sesion: requests.Session, endpoint: str, params=None) -> dict:
    url = f"{FD_BASE}/{endpoint.lstrip('/')}"
    r = sesion.get(url, params=params or {}, timeout=20)
    r.raise_for_status()
    return r.json()


def descargar_clubes_big5(token: str, progreso=None) -> pd.DataFrame:
    """
    Descarga únicamente los clubes de las cinco grandes ligas.
    Estas competiciones forman parte de la cobertura gratuita de football-data.org.

    Se intenta primero season=2025 (temporada 2025/26, la correspondiente al
    Mundial de junio de 2026). Si el plan no ofrece esa temporada histórica,
    se utiliza la lista actual de clubes como fallback.
    """
    if not token:
        raise RuntimeError("Falta FOOTBALL_DATA_TOKEN en el archivo .env")

    sesion = crear_sesion_fd(token)
    filas = []

    for i, (liga, code) in enumerate(BIG5.items(), start=1):
        datos = None

        # Intento correspondiente a 2025/26.
        try:
            datos = fd_get(
                sesion,
                f"competitions/{code}/teams",
                {"season": 2025},
            )
        except requests.exceptions.HTTPError:
            # Fallback gratuito: equipos actuales de la competición.
            datos = fd_get(sesion, f"competitions/{code}/teams")

        for team in datos.get("teams", []):
            filas.append({
                "liga": liga,
                "competition_code": code,
                "team_id": team.get("id"),
                "club_api": team.get("name"),
                "club_short": team.get("shortName"),
            })

        if progreso is not None:
            progreso.progress(
                i / len(BIG5),
                text=f"football-data.org: liga {i}/{len(BIG5)}",
            )

        # Plan gratuito: máximo 10 peticiones/min.
        time.sleep(6.2)

    df = pd.DataFrame(filas).drop_duplicates(subset=["liga", "club_api"])
    df["club_norm"] = df["club_api"].map(normalizar_texto)
    df["club_short_norm"] = df["club_short"].map(normalizar_texto)
    df.to_csv(CACHE_CLUBES_BIG5, index=False, encoding="utf-8-sig")
    return df


def clasificar_jugadores_grandes_ligas(
    jugadores: pd.DataFrame, clubes_big5: pd.DataFrame
) -> pd.DataFrame:
    df = jugadores.copy()
    df["club_norm"] = df["club_jugador"].map(normalizar_texto)

    mapa = {}
    for _, fila in clubes_big5.iterrows():
        if fila.get("club_norm"):
            mapa[fila["club_norm"]] = fila["liga"]
        if fila.get("club_short_norm"):
            mapa[fila["club_short_norm"]] = fila["liga"]

    nombres = list(mapa.keys())

    def clasificar(club_norm):
        if not club_norm:
            return "Otras ligas"
        if club_norm in mapa:
            return mapa[club_norm]

        candidato = get_close_matches(club_norm, nombres, n=1, cutoff=0.86)
        return mapa[candidato[0]] if candidato else "Otras ligas"

    df["liga_clasificada"] = df["club_norm"].map(clasificar)
    return df


# ============================================================
# 2. WIKIDATA API - FECHAS DE NACIMIENTO (GRATUITO)
# ============================================================

def sesion_wikidata() -> requests.Session:
    sesion = requests.Session()
    sesion.headers.update({
        "User-Agent": (
            "IMAT-Comillas-Mundial2026/1.0 "
            "(Ramon Tenreiro Arias; Javier Ruiz Anguera de Sojo; academic project)"
        )
    })
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )
    sesion.mount("https://", HTTPAdapter(max_retries=retry))
    return sesion


def buscar_qid_jugador(nombre: str) -> tuple[str, str | None]:
    """
    Busca en Wikidata el QID de un futbolista.
    Se priorizan resultados cuya descripción contiene football/footballer/soccer.
    """
    nombre_limpio = nombre_busqueda_wikidata(nombre)
    if not nombre_limpio:
        return nombre, None

    sesion = sesion_wikidata()

    candidatos_busqueda = [nombre_limpio]

    partes = nombre_limpio.split()
    if len(partes) >= 3:
        candidatos_busqueda.append(" ".join(partes[-3:]))
    if len(partes) >= 2:
        candidatos_busqueda.append(" ".join(partes[-2:]))

    vistos = set()

    for consulta in candidatos_busqueda:
        if consulta in vistos:
            continue
        vistos.add(consulta)

        try:
            r = sesion.get(
                WIKIDATA_API,
                params={
                    "action": "wbsearchentities",
                    "search": consulta,
                    "language": "en",
                    "uselang": "en",
                    "type": "item",
                    "limit": 7,
                    "format": "json",
                    "origin": "*",
                },
                timeout=15,
            )
            r.raise_for_status()
            resultados = r.json().get("search", [])
        except requests.exceptions.RequestException:
            continue

        # Prioridad: descripción claramente futbolística.
        for item in resultados:
            desc = (item.get("description") or "").lower()
            if (
                ("footballer" in desc or "football player" in desc or "soccer player" in desc)
                and "american football" not in desc
            ):
                return nombre, item.get("id")

        # Si no hay descripción útil, aceptar primer humano plausible solo
        # cuando el label coincide de forma fuerte con el nombre buscado.
        if resultados:
            objetivo = normalizar_texto(consulta)
            for item in resultados:
                etiqueta = normalizar_texto(item.get("label"))
                if etiqueta and (
                    etiqueta == objetivo
                    or etiqueta in objetivo
                    or objetivo in etiqueta
                ):
                    return nombre, item.get("id")

    return nombre, None


def obtener_fechas_qids(mapa_qid: dict[str, str | None]) -> pd.DataFrame:
    """
    Recupera las fechas de nacimiento P569 en lotes de hasta 50 QIDs,
    usando wbgetentities para no hacer una segunda llamada por jugador.
    """
    sesion = sesion_wikidata()

    validos = [(nombre, qid) for nombre, qid in mapa_qid.items() if qid]
    por_qid = {}
    for nombre, qid in validos:
        por_qid.setdefault(qid, []).append(nombre)

    qids = list(por_qid.keys())
    filas = []

    for inicio in range(0, len(qids), 50):
        lote = qids[inicio:inicio + 50]

        try:
            r = sesion.get(
                WIKIDATA_API,
                params={
                    "action": "wbgetentities",
                    "ids": "|".join(lote),
                    "props": "claims",
                    "format": "json",
                    "origin": "*",
                },
                timeout=30,
            )
            r.raise_for_status()
            entidades = r.json().get("entities", {})
        except requests.exceptions.RequestException:
            entidades = {}

        for qid in lote:
            entidad = entidades.get(qid, {})
            claims = entidad.get("claims", {})
            fechas = claims.get("P569", [])

            fecha = None
            if fechas:
                try:
                    valor = (
                        fechas[0]["mainsnak"]["datavalue"]["value"]["time"]
                    )
                    # Formato típico: +1997-02-06T00:00:00Z
                    fecha = valor.lstrip("+")[:10]
                except (KeyError, TypeError, IndexError):
                    fecha = None

            for nombre in por_qid.get(qid, []):
                filas.append({
                    "nombre_jugador": nombre,
                    "wikidata_qid": qid,
                    "fecha_nacimiento": fecha,
                    "fuente_fecha": "Wikidata",
                })

        time.sleep(0.2)

    # Añadir nombres sin QID.
    encontrados = {x["nombre_jugador"] for x in filas}
    for nombre in mapa_qid:
        if nombre not in encontrados:
            filas.append({
                "nombre_jugador": nombre,
                "wikidata_qid": mapa_qid.get(nombre),
                "fecha_nacimiento": None,
                "fuente_fecha": "No disponible",
            })

    return pd.DataFrame(filas)


def descargar_fechas_wikidata(jugadores: pd.DataFrame, progreso=None) -> pd.DataFrame:
    """
    Busca fechas de nacimiento de todos los nombres únicos.
    Las búsquedas se hacen en paralelo con pocos workers y el resultado se cachea.
    """
    nombres = (
        jugadores["nombre_jugador"]
        .dropna()
        .astype(str)
        .drop_duplicates()
        .tolist()
    )

    mapa_qid = {}
    total = len(nombres)
    completados = 0

    # Concurrencia moderada: acelera sin lanzar cientos de peticiones simultáneas.
    with ThreadPoolExecutor(max_workers=6) as executor:
        futuros = {
            executor.submit(buscar_qid_jugador, nombre): nombre
            for nombre in nombres
        }

        for futuro in as_completed(futuros):
            nombre = futuros[futuro]
            try:
                nombre_original, qid = futuro.result()
            except Exception:
                nombre_original, qid = nombre, None

            mapa_qid[nombre_original] = qid
            completados += 1

            if progreso is not None and (
                completados % 10 == 0 or completados == total
            ):
                progreso.progress(
                    completados / max(total, 1),
                    text=f"Wikidata: {completados}/{total} jugadores",
                )

    df = obtener_fechas_qids(mapa_qid)
    df["fecha_nacimiento"] = pd.to_datetime(
        df["fecha_nacimiento"], errors="coerce"
    )
    df.to_csv(CACHE_FECHAS, index=False, encoding="utf-8-sig")
    return df


# ============================================================
# 3. OPENSTREETMAP / NOMINATIM - ESTADIOS
# ============================================================

PAISES = {
    "USA": "United States",
    "usa": "United States",
    "MEX": "Mexico",
    "CAN": "Canada",
}


def nombre_real_estadio(nombre: str) -> str:
    if pd.isna(nombre):
        return ""
    nombre = str(nombre).strip()
    m = re.search(r"\(([^()]+)\)\s*$", nombre)
    if m:
        return m.group(1).strip()
    return nombre


def preparar_excel_estadios(partidos: pd.DataFrame) -> pd.DataFrame:
    columnas = ["estadio"]
    if "ciudad_partido" in partidos.columns:
        columnas.append("ciudad_partido")
    if "pais_partido" in partidos.columns:
        columnas.append("pais_partido")

    estadios = (
        partidos[columnas]
        .dropna(subset=["estadio"])
        .drop_duplicates()
        .sort_values("estadio")
        .reset_index(drop=True)
    )
    estadios["estadio_busqueda"] = estadios["estadio"].map(nombre_real_estadio)
    estadios.to_excel(EXCEL_ESTADIOS, index=False)
    return estadios


def geocodificar_estadios(estadios: pd.DataFrame, progreso=None) -> pd.DataFrame:
    sesion = requests.Session()
    sesion.headers.update({
        "User-Agent": (
            "imat-comillas-mundial2026/1.0 "
            "(Ramon Tenreiro Arias; Javier Ruiz Anguera de Sojo)"
        )
    })

    filas = []
    total = len(estadios)

    for i, fila in estadios.iterrows():
        estadio_real = (
            fila.get("estadio_busqueda")
            or nombre_real_estadio(fila["estadio"])
        )
        ciudad = fila.get("ciudad_partido", "")
        pais = PAISES.get(
            str(fila.get("pais_partido", "")).strip(),
            str(fila.get("pais_partido", "")).strip(),
        )

        consultas = [
            ", ".join(
                x for x in [str(estadio_real), str(ciudad), str(pais)]
                if x and x != "nan"
            ),
            ", ".join(
                x for x in [str(estadio_real), str(pais)]
                if x and x != "nan"
            ),
            ", ".join(
                x for x in [str(ciudad), str(pais)]
                if x and x != "nan"
            ),
        ]

        lat = lon = nombre_osm = None
        consulta_usada = None

        for consulta in consultas:
            if not consulta:
                continue

            params = {
                "q": consulta,
                "format": "jsonv2",
                "limit": 1,
            }

            if pais == "United States":
                params["countrycodes"] = "us"
            elif pais == "Mexico":
                params["countrycodes"] = "mx"
            elif pais == "Canada":
                params["countrycodes"] = "ca"

            try:
                r = sesion.get(
                    NOMINATIM_URL,
                    params=params,
                    timeout=20,
                )
                r.raise_for_status()
                resultados = r.json()
                if resultados:
                    lat = float(resultados[0]["lat"])
                    lon = float(resultados[0]["lon"])
                    nombre_osm = resultados[0].get("display_name")
                    consulta_usada = consulta
                    break
            except requests.exceptions.RequestException:
                pass

            time.sleep(1.1)

        registro = fila.to_dict()
        registro.update({
            "consulta_osm": consulta_usada or consultas[0],
            "latitud": lat,
            "longitud": lon,
            "nombre_osm": nombre_osm,
        })
        filas.append(registro)

        if progreso is not None:
            progreso.progress(
                (i + 1) / max(total, 1),
                text=f"OpenStreetMap: estadio {i + 1}/{total}",
            )

        time.sleep(1.1)

    df = pd.DataFrame(filas)
    df.to_csv(CACHE_ESTADIOS, index=False, encoding="utf-8-sig")
    return df


# ============================================================
# 4. ENRIQUECIMIENTO Y ANÁLISIS
# ============================================================

MESES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def construir_jugadores_enriquecidos(
    jugadores: pd.DataFrame,
    fechas: pd.DataFrame | None,
    clubes: pd.DataFrame | None,
) -> pd.DataFrame:
    df = jugadores.copy()

    if fechas is not None and not fechas.empty:
        fechas2 = fechas.copy()
        fechas2["fecha_nacimiento"] = pd.to_datetime(
            fechas2["fecha_nacimiento"], errors="coerce"
        )
        df = df.merge(
            fechas2[
                [
                    "nombre_jugador",
                    "fecha_nacimiento",
                    "wikidata_qid",
                    "fuente_fecha",
                ]
            ],
            on="nombre_jugador",
            how="left",
        )
    else:
        df["fecha_nacimiento"] = pd.NaT
        df["wikidata_qid"] = None
        df["fuente_fecha"] = "No disponible"

    if clubes is not None and not clubes.empty:
        df = clasificar_jugadores_grandes_ligas(df, clubes)
    else:
        df["liga_clasificada"] = "Sin clasificar"

    df.to_excel(EXCEL_ENRIQUECIDO, index=False)
    return df


def preparar_nacimientos(df):
    nac = df.copy()
    nac["fecha_nacimiento"] = pd.to_datetime(
        nac["fecha_nacimiento"], errors="coerce"
    )
    nac = nac.dropna(subset=["fecha_nacimiento"])
    nac["mes_num"] = nac["fecha_nacimiento"].dt.month
    nac["mes"] = nac["mes_num"].map(MESES)
    nac["trimestre"] = pd.cut(
        nac["mes_num"],
        [0, 3, 6, 9, 12],
        labels=[
            "T1 (ene-mar)",
            "T2 (abr-jun)",
            "T3 (jul-sep)",
            "T4 (oct-dic)",
        ],
    )

    conteo = (
        nac.groupby("mes", observed=False)
        .size()
        .reindex(list(MESES.values()), fill_value=0)
        .reset_index(name="jugadores")
    )
    return nac, conteo


def conclusion_nacimientos(df_completo, nac, conteo):
    total = len(df_completo)
    validos = len(nac)

    if validos == 0:
        return "No se han podido recuperar fechas de nacimiento válidas."

    t1 = int((nac["mes_num"] <= 3).sum())
    t4 = int((nac["mes_num"] >= 10).sum())
    s1 = int((nac["mes_num"] <= 6).sum())
    s2 = validos - s1
    pico = conteo.loc[conteo["jugadores"].idxmax()]

    if s1 > s2:
        lectura = (
            "La distribución muestra más jugadores nacidos en el primer semestre, "
            "compatible descriptivamente con la hipótesis planteada."
        )
    else:
        lectura = (
            "No se observa una mayor concentración en el primer semestre, por lo "
            "que los datos disponibles no apoyan claramente la hipótesis."
        )

    cobertura = 100 * validos / total if total else 0

    return (
        f"Se dispone de fecha de nacimiento para {validos} de {total} jugadores "
        f"({cobertura:.1f} %). El mes con más nacimientos es "
        f"{pico['mes']} ({int(pico['jugadores'])}). "
        f"T1: {t1}; T4: {t4}. Primer semestre: {s1}; segundo semestre: {s2}. "
        + lectura
    )


def resumen_big5(df):
    orden = list(BIG5.keys()) + ["Otras ligas"]
    general = (
        df["liga_clasificada"]
        .value_counts()
        .reindex(orden, fill_value=0)
        .rename_axis("liga")
        .reset_index(name="jugadores")
    )
    por_sel = (
        df.groupby(
            ["seleccion_nacional", "liga_clasificada"],
            observed=False,
        )
        .size()
        .reset_index(name="jugadores")
    )
    return general, por_sel


def conclusion_big5(df):
    total = len(df)
    mask = df["liga_clasificada"].isin(BIG5.keys())
    n5 = int(mask.sum())
    pct26 = 100 * n5 / total if total else 0
    pct18 = 100 * 385 / 736
    pct22 = 100 * 417 / 831

    counts = df.loc[mask, "liga_clasificada"].value_counts()
    top = counts.index[0] if not counts.empty else "N/D"
    topn = int(counts.iloc[0]) if not counts.empty else 0

    if pct26 < pct22 - 2:
        impacto = (
            "La proporción disminuye frente a 2022, compatible con una mayor "
            "diversificación tras ampliar el Mundial a 48 selecciones."
        )
    elif pct26 > pct22 + 2:
        impacto = "La proporción aumenta respecto a 2022."
    else:
        impacto = "La proporción se mantiene próxima a la de 2022."

    return (
        f"En 2026, {n5} de {total} jugadores ({pct26:.1f} %) pertenecen a las "
        f"cinco grandes ligas. En 2018 fueron 385/736 ({pct18:.1f} %) y en 2022 "
        f"417/831 ({pct22:.1f} %). La liga más representada es "
        f"{top} ({topn} jugadores). {impacto}"
    )


def historico_big5(df):
    total = len(df)
    n5 = int(df["liga_clasificada"].isin(BIG5.keys()).sum())
    out = pd.DataFrame({
        "Mundial": ["2018", "2022", "2026"],
        "Jugadores totales": [736, 831, total],
        "Jugadores 5 Grandes Ligas": [385, 417, n5],
    })
    out["Porcentaje 5 Grandes Ligas"] = (
        100
        * out["Jugadores 5 Grandes Ligas"]
        / out["Jugadores totales"]
    )
    return out


def agregar_estadios_mapa(partidos, coords, ronda):
    df = partidos.copy()

    if ronda != "Todas":
        df = df[df["ronda"].astype(str) == ronda].copy()

    df["goles_partido"] = (
        pd.to_numeric(df["marcador_local"], errors="coerce").fillna(0)
        + pd.to_numeric(df["marcador_visitante"], errors="coerce").fillna(0)
    )

    resumen = (
        df.groupby("estadio", as_index=False)
        .agg(
            partidos=("index_partido", "nunique"),
            goles=("goles_partido", "sum"),
        )
    )

    return resumen.merge(
        coords[["estadio", "latitud", "longitud", "nombre_osm"]],
        on="estadio",
        how="left",
    )


# ============================================================
# 5. STREAMLIT
# ============================================================

def main():
    st.set_page_config(
        page_title="Bloque 4 · Mundial 2026",
        page_icon="⚽",
        layout="wide",
    )

    st.title("Bloque 4 · Mundial 2026")
    st.caption(AUTORES)

    try:
        partidos = pd.read_excel(
            buscar_archivo("partidosWC26.xlsx")
        )
        jugadores = pd.read_excel(
            buscar_archivo(
                "jugadoresWC26.xlsx",
                "jugadoresWC2026.xlsx",
            )
        )
    except FileNotFoundError as e:
        st.error(str(e))
        st.stop()

    token = os.getenv("FOOTBALL_DATA_TOKEN", "").strip()

    st.sidebar.header("Adquisición de datos")

    if token:
        st.sidebar.success("FOOTBALL_DATA_TOKEN detectado")
    else:
        st.sidebar.warning(
            "No hay FOOTBALL_DATA_TOKEN. Las fechas sí pueden descargarse, "
            "pero para las grandes ligas necesitas el token gratuito."
        )

    # --------------------------------------------------------
    # Botón principal de actualización
    # --------------------------------------------------------
    if st.sidebar.button("Actualizar datos gratuitos"):
        # Fechas: no necesitan clave.
        try:
            p1 = st.sidebar.progress(
                0,
                text="Buscando fechas de nacimiento...",
            )
            fechas = descargar_fechas_wikidata(jugadores, p1)
            p1.empty()

            validas = int(fechas["fecha_nacimiento"].notna().sum())
            st.sidebar.success(
                f"Fechas obtenidas: {validas}/{len(fechas)}"
            )
        except Exception as e:
            st.sidebar.error(
                f"Error en fechas de nacimiento: {e}"
            )

        # Grandes ligas: football-data.org.
        if token:
            try:
                p2 = st.sidebar.progress(
                    0,
                    text="Consultando cinco grandes ligas...",
                )
                clubes = descargar_clubes_big5(token, p2)
                p2.empty()
                st.sidebar.success(
                    f"Clubes grandes ligas descargados: {len(clubes)}"
                )
            except Exception as e:
                st.sidebar.error(
                    f"Error en football-data.org: {e}"
                )

    # --------------------------------------------------------
    # Estadios
    # --------------------------------------------------------
    if st.sidebar.button("Preparar y geocodificar estadios"):
        try:
            estadios = preparar_excel_estadios(partidos)
            p = st.sidebar.progress(0, text="OpenStreetMap...")
            coords = geocodificar_estadios(estadios, p)
            p.empty()

            faltan = int(coords["latitud"].isna().sum())
            if faltan:
                st.sidebar.warning(
                    f"Geocodificación terminada: faltan {faltan} estadios."
                )
            else:
                st.sidebar.success(
                    f"{len(coords)} estadios geocodificados correctamente."
                )
        except Exception as e:
            st.sidebar.error(f"Error al geocodificar: {e}")

    # --------------------------------------------------------
    # Cargar cachés
    # --------------------------------------------------------
    fechas = None
    clubes = None
    coords = None

    if CACHE_FECHAS.exists():
        fechas = pd.read_csv(CACHE_FECHAS)
        fechas["fecha_nacimiento"] = pd.to_datetime(
            fechas["fecha_nacimiento"], errors="coerce"
        )

    if CACHE_CLUBES_BIG5.exists():
        clubes = pd.read_csv(CACHE_CLUBES_BIG5)

    if CACHE_ESTADIOS.exists():
        coords = pd.read_csv(CACHE_ESTADIOS)

    if not EXCEL_ESTADIOS.exists():
        preparar_excel_estadios(partidos)

    enriquecidos = construir_jugadores_enriquecidos(
        jugadores,
        fechas,
        clubes,
    )

    tab1, tab2, tab3 = st.tabs([
        "1 · Fecha de nacimiento",
        "2 · Cinco grandes ligas",
        "3 · Estadios y mapa",
    ])

    # ========================================================
    # APARTADO 3
    # ========================================================
    with tab1:
        st.header("Distribución de la fecha de nacimiento")

        if fechas is None:
            st.info(
                "Pulsa «Actualizar datos gratuitos» para recuperar las fechas."
            )
        else:
            nac, meses = preparar_nacimientos(enriquecidos)

            c1, c2, c3 = st.columns(3)
            c1.metric("Jugadores del Mundial", len(enriquecidos))
            c2.metric("Fechas disponibles", len(nac))
            cobertura = (
                100 * len(nac) / len(enriquecidos)
                if len(enriquecidos)
                else 0
            )
            c3.metric("Cobertura", f"{cobertura:.1f} %")

            fig = px.bar(
                meses,
                x="mes",
                y="jugadores",
                title="Jugadores del Mundial 2026 por mes de nacimiento",
                labels={
                    "mes": "Mes",
                    "jugadores": "Número de jugadores",
                },
            )

            if len(nac):
                fig.add_hline(
                    y=len(nac) / 12,
                    line_dash="dash",
                    annotation_text="Distribución uniforme esperada",
                )

            st.plotly_chart(fig, width="stretch")

            tri = (
                nac.groupby("trimestre", observed=False)
                .size()
                .reset_index(name="jugadores")
            )

            fig2 = px.bar(
                tri,
                x="trimestre",
                y="jugadores",
                title="Distribución por trimestre de nacimiento",
                labels={
                    "trimestre": "Trimestre",
                    "jugadores": "Jugadores",
                },
            )
            st.plotly_chart(fig2, width="stretch")

            st.subheader("Conclusión")
            st.write(
                conclusion_nacimientos(
                    enriquecidos,
                    nac,
                    meses,
                )
            )

            faltantes = enriquecidos[
                enriquecidos["fecha_nacimiento"].isna()
            ][["nombre_jugador", "seleccion_nacional"]]

            if not faltantes.empty:
                with st.expander(
                    f"Jugadores sin fecha disponible ({len(faltantes)})"
                ):
                    st.dataframe(
                        faltantes,
                        hide_index=True,
                        width="stretch",
                    )

    # ========================================================
    # APARTADO 4
    # ========================================================
    with tab2:
        st.header("Representación de las cinco grandes ligas")

        if clubes is None:
            st.info(
                "Pulsa «Actualizar datos gratuitos». "
                "Esta parte usa football-data.org."
            )
        else:
            general, por_sel = resumen_big5(enriquecidos)

            col1, col2 = st.columns(2)

            with col1:
                fig = px.bar(
                    general,
                    x="liga",
                    y="jugadores",
                    title="Jugadores del Mundial 2026 por liga",
                    labels={
                        "liga": "Liga",
                        "jugadores": "Jugadores",
                    },
                )
                st.plotly_chart(fig, width="stretch")

            with col2:
                hist = historico_big5(enriquecidos)
                fig_h = px.bar(
                    hist,
                    x="Mundial",
                    y="Porcentaje 5 Grandes Ligas",
                    text_auto=".1f",
                    title=(
                        "Peso de las cinco grandes ligas: "
                        "2018, 2022 y 2026"
                    ),
                    labels={
                        "Porcentaje 5 Grandes Ligas":
                        "% de jugadores"
                    },
                )
                st.plotly_chart(fig_h, width="stretch")

            st.subheader("Distribución por selección")

            fig_s = px.bar(
                por_sel,
                x="seleccion_nacional",
                y="jugadores",
                color="liga_clasificada",
                barmode="stack",
                title=(
                    "Procedencia liguera de los jugadores "
                    "de cada selección"
                ),
                labels={
                    "seleccion_nacional": "Selección",
                    "jugadores": "Jugadores",
                    "liga_clasificada": "Liga",
                },
            )
            st.plotly_chart(fig_s, width="stretch")

            seleccion = st.selectbox(
                "Selecciona una selección para verla en detalle",
                sorted(
                    enriquecidos[
                        "seleccion_nacional"
                    ].dropna().unique()
                ),
            )

            detalle = (
                enriquecidos[
                    enriquecidos["seleccion_nacional"]
                    == seleccion
                ]["liga_clasificada"]
                .value_counts()
                .rename_axis("liga")
                .reset_index(name="jugadores")
            )

            fig_d = px.pie(
                detalle,
                names="liga",
                values="jugadores",
                hole=0.45,
                title=f"Distribución de {seleccion}",
            )
            st.plotly_chart(fig_d, width="stretch")

            st.subheader("Conclusión")
            st.write(conclusion_big5(enriquecidos))

            with st.expander(
                "Ver clasificación jugador a jugador"
            ):
                st.dataframe(
                    enriquecidos[
                        [
                            "nombre_jugador",
                            "seleccion_nacional",
                            "club_jugador",
                            "liga_clasificada",
                        ]
                    ].sort_values(
                        [
                            "seleccion_nacional",
                            "nombre_jugador",
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )

    # ========================================================
    # APARTADOS 6 Y 7
    # ========================================================
    with tab3:
        st.header("Estadios del Mundial 2026")

        if coords is None:
            st.info(
                "Pulsa «Preparar y geocodificar estadios»."
            )
        else:
            rondas = ["Todas"] + sorted(
                partidos["ronda"]
                .dropna()
                .astype(str)
                .unique()
            )

            ronda = st.selectbox("Ronda", rondas)

            mapa = agregar_estadios_mapa(
                partidos,
                coords,
                ronda,
            )
            mapa_ok = mapa.dropna(
                subset=["latitud", "longitud"]
            ).copy()

            if mapa_ok.empty:
                st.warning(
                    "No hay coordenadas disponibles."
                )
            else:
                if hasattr(px, "scatter_map"):
                    fig = px.scatter_map(
                        mapa_ok,
                        lat="latitud",
                        lon="longitud",
                        size="partidos",
                        color="goles",
                        hover_name="estadio",
                        hover_data={
                            "partidos": True,
                            "goles": True,
                            "latitud": False,
                            "longitud": False,
                        },
                        size_max=35,
                        zoom=2.2,
                        center={"lat": 39, "lon": -98},
                        map_style="open-street-map",
                        title=f"Estadios · Ronda: {ronda}",
                    )
                else:
                    fig = px.scatter_mapbox(
                        mapa_ok,
                        lat="latitud",
                        lon="longitud",
                        size="partidos",
                        color="goles",
                        hover_name="estadio",
                        size_max=35,
                        zoom=2.2,
                        center={"lat": 39, "lon": -98},
                        mapbox_style="open-street-map",
                        title=f"Estadios · Ronda: {ronda}",
                    )

                st.plotly_chart(fig, width="stretch")

                st.dataframe(
                    mapa_ok[
                        [
                            "estadio",
                            "partidos",
                            "goles",
                            "latitud",
                            "longitud",
                        ]
                    ].sort_values(
                        ["partidos", "goles"],
                        ascending=False,
                    ),
                    width="stretch",
                    hide_index=True,
                )

    st.divider()
    st.caption(
        "Data provided by football-data.org · "
        "Fechas complementadas mediante Wikidata API · "
        "Geodatos © OpenStreetMap contributors · Uso académico."
    )


if __name__ == "__main__":
    main()
