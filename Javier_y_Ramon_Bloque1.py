# %% [markdown]
# IMPORTACIÓN DE PAQUETES

# %%
import os
import glob
import re
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from IPython.display import display

# %% [markdown]
# ABRIMOS LOS CSV

# %%
#Nos aprovechamos del paquete glob para abrir todos los archivos dentro de esta carpeta que coinciden con lo escrito en este caso csv.
archivos_csv = glob.glob('*.csv')

datasets = {}

for archivo in archivos_csv:
  nombre_limpio = os.path.basename(archivo)  # Extrae solo 'matches_mundial2026.csv'
  try:
    df = pd.read_csv(archivo, sep=';', encoding='utf-8-sig')
    if len(df.columns) == 1:
      df = pd.read_csv(archivo, sep=',', encoding='utf-8-sig')
  except Exception:
    df = pd.read_csv(archivo, sep=',', encoding='utf-8-sig')

  datasets[nombre_limpio] = df

# %% [markdown]
# PUNTO 1

# %%
for df in datasets:
  print(f"----Primeras 10 filas de {df}----")
  print(f"\nDimensiones, {datasets[df].shape}, (filas, columas)")
  display(datasets[df].head(10))
  print(f"\nTipos, {datasets[df].dtypes}")
  print("\n")
  print("\n")
  print("\n")


# %% [markdown]
# PUNTO 2

# %%
#Creamos los tres dataframes que nos piden, y los dejamos vacios para posteriormente añadirles la información que se requiera.
df_partidos = pd.DataFrame()
df_eventos = pd.DataFrame()
df_jugadores = pd.DataFrame()

# %% [markdown]
# PUNTO 3

# %%
#Creamos tres listas, cada una contenida con las colmnas que debe contener cada dataframe, creamos también unos mapeos para conocer el nombre con el que estan guardados estos datos en los csv.
#Los mapeos han sido creados en base a la info obtenida en el apartado 1.

columnas_partidos = ["fecha_partido", "ronda", "estadio", "ciudad_partido", "pais_partido", "seleccion_local", "seleccion_visitante", "marcador_local", "marcador_visitante", "prorroga", "penalty_local", "penalty_visitante", "arbitro_partido"]
mapeo_columnas_partidos = {
    'fecha_partido': 'date',
    'ronda': 'stage_name',
    'estadio': 'stadium_name',
    'ciudad_partido': 'city',
    'pais_partido': 'country',
    'seleccion_local': 'home_team',
    'seleccion_visitante': 'away_team',
    'marcador_local': 'home_score',
    'marcador_visitante': 'away_score',
    'prorroga': 'result_type',
    'penalty_local': 'home_penalty_score',
    'penalty_visitante': 'away_penalty_score',
    'arbitro_partido': 'name',
}



columnas_jugadores = ["seleccion_nacional", "club_jugador", "partidos_seleccion", "posicion", "valor_mercado", "partidos_jugados", "minutos_jugados", "goles", "asistencias", "tiros", "tarjetas_amarillas", "tarjetas_rojas", "paradas", "goles_concedidos", "calificacion_media"]
mapeo_columnas_jugadores = {
    'seleccion_nacional': 'team_name',
    'club_jugador': 'club_team',
    'partidos_seleccion': 'caps',
    'posicion': 'position',
    'valor_mercado': 'market_value_eur',
    'partidos_jugados': 'matches_played',
    'minutos_jugados': 'minutes_played',
    'goles': 'goals',
    'asistencias': 'assists',
    'tiros': 'shots',
    'tarjetas_amarillas': 'yellow_cards',
    'tarjetas_rojas': 'red_cards',
    'paradas': 'saves',
    'goles_concedidos': 'goals_conceded',
    'calificacion_media': 'average_rating',
}



columnas_eventos = ["minuto_evento", "index_partido", "nombre_jugador", "tipo_evento", "seleccion_evento"]
mapeo_columnas_eventos = {
    'minuto_evento': 'minute',
    'index_partido': 'match_id',
    'nombre_jugador': 'player_name',
    'tipo_evento': 'event_type',
    'seleccion_evento': 'team_name',
}

# %%
# =========================================================================
# 1. TABLA AUXILIAR Y DATAFRAME FINAL: PARTIDOS
# =========================================================================
# Unimos matches con venues, referees, stages y los nombres de las selecciones
aux_partidos = pd.merge(
    datasets['matches_mundial2026.csv'],
    datasets['worldcup_venues.csv'],
    on='venue_id',
    how='left',
)
aux_partidos = pd.merge(
    aux_partidos,
    datasets['index_referees.csv'],
    on='referee_id',
    how='left',
)
aux_partidos = pd.merge(
    aux_partidos,
    datasets['tournament_stages.csv'],
    on='stage_id',
    how='left',
)

# Obtenemos el nombre de la Selección Local
aux_partidos = pd.merge(
    aux_partidos,
    datasets['2026nationalteams.csv'][['team_id', 'team_name']],
    left_on='home_team_id',
    right_on='team_id',
    how='left',
).rename(columns={'team_name': 'home_team'})

# Obtenemos el nombre de la Selección Visitante
aux_partidos = pd.merge(
    aux_partidos,
    datasets['2026nationalteams.csv'][['team_id', 'team_name']],
    left_on='away_team_id',
    right_on='team_id',
    how='left',
).rename(columns={'team_name': 'away_team'})

df_partidos = pd.DataFrame()
for col_final in columnas_partidos:
  col_origen = mapeo_columnas_partidos[col_final]
  if col_origen in aux_partidos.columns:
    df_partidos[col_final] = aux_partidos[col_origen]

# Asignamos el índice obligatorio
df_partidos.index = aux_partidos['match_id']
df_partidos.index.name = 'index_partido'

df_partidos['prorroga'] = df_partidos['prorroga'].apply(lambda x: 'NO' if x == 'Regular' else 'SI')

print(df_partidos['prorroga'].value_counts())

df_partidos['penalty_local'] = (df_partidos['penalty_local'].div(10).fillna(0).astype(int))

df_partidos['penalty_visitante'] = (df_partidos['penalty_visitante'].div(10).fillna(0).astype(int))

# =========================================================================
# 2. TABLA AUXILIAR Y DATAFRAME FINAL: JUGADORES
# =========================================================================
# Unimos estadísticas con datos personales/club y selecciones
aux_jugadores = pd.merge(
    datasets['2026player_stats.csv'],
    datasets['2026squads_and_players.csv'],
    on='player_id',
    how='left',
    suffixes=('', '_squad'),
)
aux_jugadores = pd.merge(
    aux_jugadores,
    datasets['2026nationalteams.csv'],
    on='team_id',
    how='left',
)

df_jugadores = pd.DataFrame()
for col_final in columnas_jugadores:
  col_origen = mapeo_columnas_jugadores[col_final]
  if col_origen in aux_jugadores.columns:
    df_jugadores[col_final] = aux_jugadores[col_origen]

# Asignamos el índice obligatorio (nombre_jugador)
col_nombre = (
    'player_name'
    if 'player_name' in aux_jugadores.columns
    else 'player_name_squad'
)
df_jugadores.index = aux_jugadores[col_nombre]
df_jugadores.index.name = 'nombre_jugador'
print(df_partidos['penalty_local'].value_counts(dropna=False))
print(df_partidos['penalty_visitante'].value_counts(dropna=False))


# =========================================================================
# 3. TABLA AUXILIAR Y DATAFRAME FINAL: EVENTOS
# =========================================================================
# Unimos el registro de eventos con los nombres de jugadores y selecciones
aux_eventos = pd.merge(
    datasets['2026match_register.csv'],
    datasets['2026squads_and_players.csv'][['player_id', 'player_name']],
    on='player_id',
    how='left',
)
aux_eventos = pd.merge(
    aux_eventos,
    datasets['2026nationalteams.csv'][['team_id', 'team_name']],
    on='team_id',
    how='left',
)

df_eventos = pd.DataFrame()
for col_final in columnas_eventos:
  col_origen = mapeo_columnas_eventos[col_final]
  if col_origen in aux_eventos.columns:
    df_eventos[col_final] = aux_eventos[col_origen]

# Asignamos el índice obligatorio
df_eventos.index = aux_eventos['event_id']
df_eventos.index.name = 'index_evento'

# %% [markdown]
# PARTE 4

# %%
#Hacemos display de cada data frame para ver como están distrbuidos los datos
print("--- Describe Partidos ---")
display(df_partidos.describe(include='all'))

print("--- Describe Eventos ---")
display(df_eventos.describe(include='all'))

print("--- Describe Jugadores ---")
display(df_jugadores.describe(include='all'))

# %%
print("-------Info de df_partidos-------")
print()
for columna in df_partidos:
    if df_partidos[columna].isna().sum() >= 1:
        print(f"En la columna {columna} de df_partidos, hay {df_partidos[columna].isna().sum()} valores nulos")

if df_partidos.duplicated().sum() >= 1:
    print(f"En df_partidos, hay {df_partidos.duplicated().sum()} filas repetidas") 
    df_partidos = df_partidos.drop_duplicates()
if df_partidos.index.duplicated().sum() >= 1:
    print(f"En df_partidos, hay {df_partidos.index.duplicated().sum()} índices"
        " repetidos\n")
    df_partidos = df_partidos.groupby(level=0).first()


#Si quisiera cambiar los datos nulos por 0 o un mensaje dependiendo del tipo se haría así.
#Lo dejo comentado ya que en este caso nos es más conveniente dejarlos sin corregir porque más adelante, en el punto 7 vamos a correjirlos mediante imputación.
#for columna in df_partidos.columns:
  # Comprueba si la columna es de cualquier tipo numérico (int, float, etc.)
#  if np.issubdtype(df_partidos[columna].dtype, np.number):
#    df_partidos[columna] = df_partidos[columna].fillna(0)
#  else:
#    df_partidos[columna] = df_partidos[columna].fillna('Sin información')   

print()



print("-------Info de df_jugadores-------")
print()
for columna in df_jugadores:
    if df_jugadores[columna].isna().sum() >= 1:
        print(f"En la columna {columna} de df_jugadores, hay {df_jugadores[columna].isna().sum()} valores nulos")
        
if df_jugadores.duplicated().sum() >= 1:
    print(f"En df_jugadores, hay {df_jugadores.duplicated().sum()} filas repetidas") 
    df_jugadores = df_jugadores.drop_duplicates()
if df_jugadores.index.duplicated().sum() >= 1:
    print(f"En df_jugadores, hay {df_jugadores.index.duplicated().sum()} índices"
        " repetidos\n")
    df_jugadores = df_jugadores.groupby(level=0).first()

#Al igual que en df_partidos, ño dejo comentado ya que en este caso nos es más conveniente dejarlos sin corregir porque más adelante, en el punto 7 vamos a correjirlos mediante imputación.
#for columna in df_jugadores.columns:
#  if np.issubdtype(df_jugadores[columna].dtype, np.number):
#    df_jugadores[columna] = df_jugadores[columna].fillna(0)
#  else:
#    df_jugadores[columna] = df_jugadores[columna].fillna('Sin información')   

print()



print("-------Info de df_eventos-------")
print()
for columna in df_eventos:
    if df_eventos[columna].isna().sum() >= 1:
        print(f"En la columna {columna} de df_eventos, hay {df_eventos[columna].isna().sum()} valores nulos")

        
if df_eventos.duplicated().sum() >= 1:
    print(f"En df_eventos, hay {df_eventos.duplicated().sum()} filas repetidas") 
    df_eventos = df_eventos.drop_duplicates()
if df_eventos.index.duplicated().sum() >= 1:
    print(f"En df_eventos, hay {df_eventos.index.duplicated().sum()} índices"
        " repetidos\n")
    df_eventos = df_eventos.groupby(level=0).first()

#for columna in df_eventos.columns:
#  if np.issubdtype(df_eventos[columna].dtype, np.number):
#    df_eventos[columna] = df_eventos[columna].fillna(0)
#  else:
#    df_eventos[columna] = df_eventos[columna].fillna('Sin información')   
    

print()

print("Con respecto a los datos anómalos, podemos observar mediante a los describe realizados anteriormente una gran cantidad de datos inconsistentes.\n" \
"Para empezar a simple vista vemos una gran cantidad de valores NaN (Not a number), valores pendientes de cambios o no recogidos.\nEn el data frame eventos podemos observar valores ilógicos, como minutos negativos en la columna minuto evento," \
" también vemos valores atípicos como un minuto de evento 300.\nPasando al data frame partidos columnas como prorroga tienen un valor único ('Regular') o contienen únicamente ceros/nulos como penalty_local y penalty_visitante (mean = 0.0, max = 0.0).\n" \
"Luego pasando al data frame jugadores podemos ver valores en cero, es decir posibles faltantes, en la columna valor de mercado vemos que el mínimo es 0, lo que indica registros sin cotización o datos pendientes de imputación.")

# %% [markdown]
# PUNTO 5

# %%
# 1. Definir la condición para los minutos válidos:
condicion_minuto = (
    (df_eventos['minuto_evento'] >= 0) & (df_eventos['minuto_evento'] <= 130)
) | (df_eventos['minuto_evento'].isna())

# 2. Homogeneizar etiquetas duplicadas en 'tipo_evento'
df_eventos['tipo_evento'] = df_eventos['tipo_evento'].replace({
    'Review VAR': 'VAR Review'
})

# 3. Eliminar eventos con tipo_evento nulo (None)
condicion_evento = df_eventos['tipo_evento'].notna()

# 4. Aplicar el filtro final
df_eventos = df_eventos[condicion_minuto & condicion_evento].copy()

print("Tipos de eventos únicos tras corregir:", df_eventos['tipo_evento'].unique())
print(f"Filtrado completado. Registros restantes en df_eventos: {len(df_eventos)}")

# %% [markdown]
# PUNTO 6
# 

# %%
print("Valores únicos en fecha_partido:")
print(df_partidos['fecha_partido'].unique())

# %%
def limpiar_fecha(fecha):
    # Si ya es una fecha de pandas, la devolvemos tal cual
    if isinstance(fecha, pd.Timestamp):
        return fecha
    
    fecha = str(fecha).strip()

    # 11/06/2026
    if re.fullmatch(r'\d{2}/\d{2}/\d{4}', fecha):
        parte1, parte2, anio = fecha.split('/')

        p1 = int(parte1)
        p2 = int(parte2)

        # Si la primera parte es mayor que 12, solo puede ser el día
        if p1 > 12:
            return pd.to_datetime(fecha, format='%d/%m/%Y', errors='coerce')

        # Si la segunda parte es mayor que 12, solo puede ser el día
        elif p2 > 12:
            return pd.to_datetime(fecha, format='%m/%d/%Y', errors='coerce')

        # Si ambas son <= 12, probamos ambas interpretaciones
        else:
            fecha_dm = pd.to_datetime(fecha, format='%d/%m/%Y', errors='coerce')
            fecha_md = pd.to_datetime(fecha, format='%m/%d/%Y', errors='coerce')

            # Nos quedamos con la que caiga en junio o julio
            if fecha_dm.month in [6, 7]:
                return fecha_dm
            elif fecha_md.month in [6, 7]:
                return fecha_md
            else:
                return pd.NaT

    # 14.06.2026
    elif re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', fecha):
        return pd.to_datetime(fecha, format='%d.%m.%Y', errors='coerce')

    # 06-15-2026  -> mes-día-año
    elif re.fullmatch(r'\d{2}-\d{2}-\d{4}', fecha):
        return pd.to_datetime(fecha, format='%m-%d-%Y', errors='coerce')

    # 13-jun-26
    elif re.fullmatch(r'\d{2}-[A-Za-z]{3}-\d{2}', fecha):
        return pd.to_datetime(fecha, format='%d-%b-%y', errors='coerce')

    # 20260614
    elif re.fullmatch(r'\d{8}', fecha):
        return pd.to_datetime(fecha, format='%Y%m%d', errors='coerce')

    # 2026-06-13T19:00:00Z
    elif re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', fecha):
        return pd.to_datetime(fecha, format='%Y-%m-%dT%H:%M:%SZ', errors='coerce')

    # 12 June 2026
    elif re.fullmatch(r'\d{1,2} [A-Za-z]+ \d{4}', fecha):
        return pd.to_datetime(fecha, format='%d %B %Y', errors='coerce')

    # June 13, 2026
    elif re.fullmatch(r'[A-Za-z]+ \d{1,2}, \d{4}', fecha):
        return pd.to_datetime(fecha, format='%B %d, %Y', errors='coerce')

    # Jun 14 2026
    elif re.fullmatch(r'[A-Za-z]{3} \d{1,2} \d{4}', fecha):
        return pd.to_datetime(fecha, format='%b %d %Y', errors='coerce')

    # 14 de junio de 2026
    elif re.fullmatch(r'\d{1,2} de [A-Za-z]+ de \d{4}', fecha):
        meses = {
            'enero': '01', 'febrero': '02', 'marzo': '03',
            'abril': '04', 'mayo': '05', 'junio': '06',
            'julio': '07', 'agosto': '08', 'septiembre': '09',
            'octubre': '10', 'noviembre': '11', 'diciembre': '12'
        }

        partes = fecha.split()
        dia = partes[0]
        mes = meses[partes[2].lower()]
        anio = partes[4]

        return pd.to_datetime(f'{dia}/{mes}/{anio}', format='%d/%m/%Y')

    return pd.NaT

df_partidos['fecha_partido'] = df_partidos['fecha_partido'].apply(limpiar_fecha)
df_partidos['fecha_partido'] = df_partidos['fecha_partido'].dt.normalize()

print(df_partidos['fecha_partido'].head(20))
print("Fechas nulas:", df_partidos['fecha_partido'].isna().sum())


# %%
print(df_partidos['fecha_partido'].unique())
print("Fechas nulas:", df_partidos['fecha_partido'].isna().sum())

# %% [markdown]
# PUNTO 7

# %%
# Convertimos los valores 0 de mercado en NaN
df_jugadores['valor_mercado'] = df_jugadores['valor_mercado'].replace(0, np.nan)

# Calculamos la media de valor de mercado de cada selección
media_por_seleccion = (df_jugadores.groupby('seleccion_nacional')['valor_mercado'].transform('mean'))

# Imputamos los valores faltantes con la media de su selección
df_jugadores['valor_mercado'] = (df_jugadores['valor_mercado'].fillna(media_por_seleccion))

# Comprobaciones
print("Nulos restantes:", df_jugadores['valor_mercado'].isna().sum())
print("Valores 0 restantes:", (df_jugadores['valor_mercado'] == 0).sum())

# %%
print(df_jugadores['calificacion_media'].isna().sum())

print(df_jugadores[df_jugadores['calificacion_media'].isna()][
    ['seleccion_nacional', 'posicion', 'goles', 'asistencias',
     'tarjetas_amarillas', 'tarjetas_rojas',
     'paradas', 'goles_concedidos', 'calificacion_media']
])

# %%
faltantes_jugando = df_jugadores[
    (df_jugadores['calificacion_media'].isna()) &
    (df_jugadores['minutos_jugados'] > 0)
]

print(faltantes_jugando['posicion'].value_counts())

# Variables que usaremos para predecir la calificación
variables_campo = [
    'goles',
    'asistencias',
    'tarjetas_amarillas',
    'tarjetas_rojas'
]

# Jugadores de campo que sí tienen calificación
campo_entrenamiento = df_jugadores[
    (df_jugadores['posicion'] != 'GK') &
    (df_jugadores['calificacion_media'].notna()) &
    (df_jugadores['minutos_jugados'] > 0)
].copy()

# Datos de entrada
X_campo = campo_entrenamiento[variables_campo].fillna(0)

# Variable que queremos predecir
y_campo = campo_entrenamiento['calificacion_media']

# Creamos y entrenamos el modelo
modelo_campo = LinearRegression()
modelo_campo.fit(X_campo, y_campo)

# Jugadores de campo con calificación faltante
campo_faltantes = df_jugadores[
    (df_jugadores['posicion'] != 'GK') &
    (df_jugadores['calificacion_media'].isna()) &
    (df_jugadores['minutos_jugados'] > 0)
].copy()

# Preparamos sus estadísticas
X_campo_faltantes = campo_faltantes[variables_campo].fillna(0)

# Predecimos sus calificaciones
predicciones_campo = modelo_campo.predict(X_campo_faltantes)

# Guardamos las predicciones en el dataframe
df_jugadores.loc[
    campo_faltantes.index,
    'calificacion_media'
] = predicciones_campo

# %%
variables_porteros = [
    'paradas',
    'goles_concedidos',
    'tarjetas_amarillas',
    'tarjetas_rojas'
]

# Porteros que sí tienen calificación
porteros_entrenamiento = df_jugadores[
    (df_jugadores['posicion'] == 'GK') &
    (df_jugadores['calificacion_media'].notna()) &
    (df_jugadores['minutos_jugados'] > 0)
].copy()

X_porteros = porteros_entrenamiento[variables_porteros].fillna(0)
y_porteros = porteros_entrenamiento['calificacion_media']

# Entrenamos el modelo
modelo_porteros = LinearRegression()
modelo_porteros.fit(X_porteros, y_porteros)

# Porteros con calificación faltante
porteros_faltantes = df_jugadores[
    (df_jugadores['posicion'] == 'GK') &
    (df_jugadores['calificacion_media'].isna()) &
    (df_jugadores['minutos_jugados'] > 0)
].copy()

X_porteros_faltantes = porteros_faltantes[variables_porteros].fillna(0)

# Predecimos
predicciones_porteros = modelo_porteros.predict(X_porteros_faltantes)

# Guardamos las predicciones
df_jugadores.loc[
    porteros_faltantes.index,
    'calificacion_media'
] = predicciones_porteros

# %%
print(
    "Nulos restantes en jugadores que han jugado:",
    df_jugadores[
        df_jugadores['minutos_jugados'] > 0
    ]['calificacion_media'].isna().sum()
)

# %%
df_eventos['minuto_evento'] = pd.to_numeric(df_eventos['minuto_evento'],errors='coerce')
df_eventos = df_eventos.sort_values(['index_partido', 'index_evento'])
df_eventos['minuto_evento'] = (df_eventos.groupby('index_partido')['minuto_evento'].transform(lambda x: x.interpolate()))
print("Nulos restantes en minuto_evento:",df_eventos['minuto_evento'].isna().sum())
df_eventos[df_eventos['minuto_evento'].isna()]

# %%
df_eventos['minuto_evento'] = (df_eventos.groupby('index_partido')['minuto_evento'].transform(lambda x: x.interpolate().bfill()))
print("Nulos restantes en minuto_evento:",df_eventos['minuto_evento'].isna().sum())

# %% [markdown]
# PUNTO 8
# 

# %%
partidos = df_partidos.copy()
eventos = df_eventos.copy()
jugadores = df_jugadores.copy()

partidos.to_excel('partidosWC26.xlsx', index=True)
eventos.to_excel('eventosWC26.xlsx', index=True)
jugadores.to_excel('jugadoresWC2026.xlsx', index=True)

print("Archivos exportados")

# %%



