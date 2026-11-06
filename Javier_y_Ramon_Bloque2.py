import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st
import plotly.graph_objects as go

# Cargamos los datos
partidos = pd.read_excel('partidosWC26.xlsx')
eventos = pd.read_excel('eventosWC26.xlsx')
jugadores = pd.read_excel('jugadoresWC26.xlsx')

st.title("Bloque 2 - Mundial 2026")

# Creamos dos pestañas para separar los ejercicios
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8= st.tabs([
    "Apartado 1 - Francia vs Inglaterra",
    "Apartado 2 - Heatmap",
    "Apartado 3 - Eventos por selección",
    "Apartado 4 - Valor de mercado vs Calificación",
    "Apartado 5 - Top 15 mejores jugadores",
    "Apartado 6 - Gráfico de Burbujas",
    "Apartado 7 - Tarjetas por partido y ronda",
    "Apartado 8 - Índice de Intervención Arbitral"
])


# =========================================================
# APARTADO 1
# =========================================================
with tab1:
    st.header("Apartado 1 - Eventos del Francia - Inglaterra (6-4)")

    partido = partidos[(partidos['seleccion_local'] == 'France') &(partidos['seleccion_visitante'] == 'England')]

    id_partido = partido['index_partido'].iloc[0]

    eventos_partido = eventos[eventos['index_partido'] == id_partido].copy()

    eventos_partido = eventos_partido.sort_values('minuto_evento')

    fig_partido = px.scatter(
        eventos_partido,
        x='minuto_evento',
        y='tipo_evento',
        color='tipo_evento',
        hover_name='nombre_jugador',
        hover_data=['seleccion_evento'],
        title='Eventos del Francia - Inglaterra (6-4)',
        labels={
            'minuto_evento': 'Minuto',
            'tipo_evento': 'Tipo de evento',
            'seleccion_evento': 'Selección'
        }
    )

    fig_partido.update_traces(marker_size=14)
    st.plotly_chart(fig_partido, width='stretch')


# =========================================================
# APARTADO 2
# =========================================================
with tab2:
    st.header("Apartado 2 - Densidad de eventos por intervalo")

    eventos_con_ronda = eventos.merge(partidos[['index_partido', 'ronda']],on='index_partido',how='left')

    eventos_con_ronda['intervalo'] = pd.cut(eventos_con_ronda['minuto_evento'],bins=[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 120],right=False)

    eventos_con_ronda['intervalo'] = eventos_con_ronda['intervalo'].astype(str)

    tipo_seleccionado = st.selectbox('Tipo de evento',['Todos'] + sorted(eventos_con_ronda['tipo_evento'].dropna().unique()))

    ronda_seleccionada = st.selectbox('Ronda',['Todas'] + sorted(eventos_con_ronda['ronda'].dropna().unique()))

    datos_filtrados = eventos_con_ronda.copy()

    if tipo_seleccionado != 'Todos':
        datos_filtrados = datos_filtrados[datos_filtrados['tipo_evento'] == tipo_seleccionado]

    if ronda_seleccionada != 'Todas':
        datos_filtrados = datos_filtrados[datos_filtrados['ronda'] == ronda_seleccionada]

    tabla_heatmap = (datos_filtrados.groupby(['tipo_evento', 'intervalo'], observed=False).size().unstack(fill_value=0))

    if not tabla_heatmap.empty:
        fig_heatmap = px.imshow(
            tabla_heatmap,
            text_auto=True,
            aspect='auto',
            title='Densidad de eventos por intervalo de partido',
            labels={
                'x': 'Intervalo de minutos',
                'y': 'Tipo de evento',
                'color': 'Número de eventos'
            }
        )

        st.plotly_chart(fig_heatmap, width='stretch')
    else:
        st.warning("No hay datos para los filtros seleccionados.")


# =========================================================
# APARTADO 3
# =========================================================
with tab3:
    st.header("Apartado 3 - Eventos por selección")

    eventos_equipos = eventos.merge(partidos[['index_partido', 'seleccion_local', 'seleccion_visitante']],on='index_partido',how='left')

    seleccion_elegida = st.selectbox('Selecciona una selección',sorted(pd.concat([partidos['seleccion_local'],partidos['seleccion_visitante']]).dropna().unique()))

    eventos_seleccion = eventos_equipos[(eventos_equipos['seleccion_local'] == seleccion_elegida) |(eventos_equipos['seleccion_visitante'] == seleccion_elegida)].copy()
    eventos_seleccion['sentido'] = eventos_seleccion['seleccion_evento'].apply(lambda x: 'A favor' if x == seleccion_elegida else 'En contra')

    resumen_eventos = (eventos_seleccion.groupby(['tipo_evento', 'sentido']).size().reset_index(name='cantidad'))

    fig_eventos = px.sunburst(
        resumen_eventos,
        path=['tipo_evento', 'sentido'],
        values='cantidad',
        title=f'Eventos de {seleccion_elegida} en el Mundial'
    )

    st.plotly_chart(fig_eventos, width='stretch')


# =========================================================
# APARTADO 4
# =========================================================
with tab4:
    st.header("Apartado 4 - Valor de mercado vs Calificación media")

    COL_NOMBRE = 'nombre_jugador'
    COL_SELECCION = 'seleccion_nacional'
    COL_POSICION = 'posicion'
    COL_VALOR = 'valor_mercado'
    COL_RATING = 'calificacion_media'
    COL_MINUTOS = 'minutos_jugados'
    COL_PARTIDOS = 'partidos_jugados'

    # Filtro base: al menos 180 minutos y datos válidos en ambas variables
    base = jugadores[jugadores[COL_MINUTOS] >= 180].dropna(subset=[COL_VALOR, COL_RATING]).copy()

    criterio = st.radio('Filtrar por', ['Sin filtro', 'Selección', 'Partidos jugados', 'Posición'], horizontal=True)

    datos = base
    if criterio == 'Selección':
        sel = st.multiselect('Selección', sorted(base[COL_SELECCION].dropna().unique()))
        if sel:
            datos = base[base[COL_SELECCION].isin(sel)]
    elif criterio == 'Posición':
        pos = st.multiselect('Posición', sorted(base[COL_POSICION].dropna().unique()))
        if pos:
            datos = base[base[COL_POSICION].isin(pos)]
    elif criterio == 'Partidos jugados':
        pmin, pmax = int(base[COL_PARTIDOS].min()), int(base[COL_PARTIDOS].max())
        if pmin < pmax:
            rango = st.slider('Partidos jugados', pmin, pmax, (pmin, pmax))
            datos = base[base[COL_PARTIDOS].between(*rango)]

    escala_log = st.checkbox('Escala logarítmica en valor de mercado', value=True)

    if len(datos) >= 3:
        fig = px.scatter(
            datos,
            x=COL_VALOR,
            y=COL_RATING,
            color=COL_POSICION,
            hover_name=COL_NOMBRE,
            hover_data=[COL_SELECCION, COL_PARTIDOS, COL_MINUTOS],
            trendline='ols',            # requiere: pip install statsmodels
            log_x=escala_log,
            title='Valor de mercado vs Calificación media (≥180 min)',
            labels={COL_VALOR: 'Valor de mercado (€)', COL_RATING: 'Calificación media'}
        )
        fig.update_traces(marker_size=9, selector=dict(mode='markers'))
        st.plotly_chart(fig, width='stretch')

        corr = datos[COL_VALOR].corr(datos[COL_RATING])

        c1, c2 = st.columns(2)
        c1.metric('Jugadores', len(datos))
        c2.metric('Correlación (r)', f'{corr:.2f}')

    else:
        st.warning("No hay suficientes jugadores para los filtros seleccionados.")


# =========================================================
# APARTADO 5
# =========================================================
with tab5:
    st.header("Apartado 5 - Top 15 mejores jugadores")

    C_NOMBRE = 'nombre_jugador'
    C_SELECCION = 'seleccion_nacional'
    C_MIN = 'minutos_jugados'
    C_GOLES = 'goles'
    C_ASIST = 'asistencias'
    C_CONCEDIDOS = 'goles_concedidos'
    C_AMARILLAS = 'tarjetas_amarillas'
    C_ROJAS = 'tarjetas_rojas'
    C_VALOR = 'valor_mercado'

    jugadores['goles_min'] = jugadores[C_GOLES] / jugadores[C_MIN]
    jugadores['ga_min'] = (jugadores[C_GOLES] + jugadores[C_ASIST]) / jugadores[C_MIN]
    jugadores['asist_min'] = jugadores[C_ASIST] / jugadores[C_MIN]
    jugadores['concedidos_min'] = jugadores[C_CONCEDIDOS] / jugadores[C_MIN]
    jugadores['amarillas_min'] = jugadores[C_AMARILLAS] / jugadores[C_MIN]
    jugadores['rojas_min'] = jugadores[C_ROJAS] / jugadores[C_MIN]

    pesos = {
        'goles_min':      0.25,   # positivas
        'ga_min':         0.20,
        'asist_min':      0.15,
        'concedidos_min': -0.20,  # negativas (restan)
        'amarillas_min':  -0.10,
        'rojas_min':      -0.10,
    }
    for metrica in pesos:
        jugadores[metrica + '_pct'] = jugadores[metrica].rank(pct=True)

    jugadores['metrica_agregada'] = sum(jugadores[m + '_pct'] * p for m, p in pesos.items())

    with st.expander("Pesos de la métrica agregada"):
        st.write(pesos)

    jugadores['ranking_mercado'] = jugadores[C_VALOR].rank(ascending=False, method='min')

    opciones = {
        'Métrica agregada': 'metrica_agregada',
        'Goles + asistencias / minuto': 'ga_min',
        'Goles / minuto': 'goles_min',
        'Asistencias / minuto': 'asist_min',
    }
    nombre_metrica = st.selectbox('Métrica para el top 15', list(opciones.keys()))
    col_metrica = opciones[nombre_metrica]

    min_ranking = st.slider('Minutos mínimos para entrar en el ranking (0 = sin filtro)', 0, 300, 90, step=15)

    candidatos = jugadores[jugadores[C_MIN] >= min_ranking].dropna(subset=[col_metrica, 'ranking_mercado'])
    top15 = candidatos.sort_values(col_metrica, ascending=False).head(15).copy()
    top15['etiqueta_mercado'] = 'Mercado: ' + top15['ranking_mercado'].astype(int).astype(str) + 'º'

    fig_top = px.bar(
        top15,
        x=col_metrica,
        y=C_NOMBRE,
        orientation='h',
        text='etiqueta_mercado',
        color='ranking_mercado',
        color_continuous_scale='RdYlGn_r',
        hover_data=[C_SELECCION, C_MIN, C_VALOR],
        title=f'Top 15 en {nombre_metrica} (con su ranking en valor de mercado)',
        labels={col_metrica: nombre_metrica, C_NOMBRE: 'Jugador', 'ranking_mercado': 'Ranking mercado'}
    )
    fig_top.update_yaxes(categoryorder='total ascending')   # el mejor arriba
    fig_top.update_traces(textposition='outside')
    st.plotly_chart(fig_top, width='stretch')

    top15_mercado = set(jugadores.nsmallest(15, 'ranking_mercado')[C_NOMBRE])
    coinciden = []
    for j in top15[C_NOMBRE]:
        if j in top15_mercado:
            coinciden.append(j)
    corr_rankings = candidatos[col_metrica].rank(ascending=False).corr(candidatos['ranking_mercado'])

    c1, c2 = st.columns(2)
    c1.metric('Del top 15 de rendimiento, también en el top 15 de mercado', f'{len(coinciden)} de 15')
    c2.metric('Correlación entre ranking de rendimiento y de mercado', f'{corr_rankings:.2f}')
    if coinciden:
        st.write("Coinciden:", ", ".join(coinciden))


# =========================================================
# APARTADO 6
# =========================================================
with tab6:
    st.header("Apartado 6 - Minutos, calificación y valor de mercado")

    C_NOMBRE = 'nombre_jugador'
    C_SELECCION = 'seleccion_nacional'
    C_POSICION = 'posicion'
    C_MIN = 'minutos_jugados'
    C_RATING = 'calificacion_media'
    C_VALOR = 'valor_mercado'
    C_GOLES = 'goles'

    # Solo quitamos filas sin datos o con valor de mercado 0 (no se puede dibujar una burbuja)
    bub = jugadores.dropna(subset=[C_MIN, C_RATING, C_VALOR]).copy()
    bub = bub[(bub[C_VALOR] > 0) & (bub[C_MIN] > 0)]

    # Color específico para los que han marcado
    bub['Goleador'] = np.where(bub[C_GOLES] > 0, 'Ha marcado', 'No ha marcado')

    # Filtros por selección y posición
    col1, col2 = st.columns(2)
    sel = col1.multiselect('Selección', sorted(bub[C_SELECCION].dropna().unique()), key='sel_burbujas')
    pos = col2.multiselect('Posición', sorted(bub[C_POSICION].dropna().unique()), key='pos_burbujas')

    if sel:
        bub = bub[bub[C_SELECCION].isin(sel)]
    if pos:
        bub = bub[bub[C_POSICION].isin(pos)]

    min_burbujas = st.slider('Minutos mínimos (0 = sin filtro)', 0, 600, 0, step=30, key='min_burbujas')
    bub = bub[bub[C_MIN] >= min_burbujas]

    if len(bub) >= 3:
        fig_bub = px.scatter(
            bub,
            x=C_MIN,
            y=C_RATING,
            size=C_VALOR,
            size_max=45,
            color='Goleador',
            color_discrete_map={'Ha marcado': '#e63946', 'No ha marcado': '#adb5bd'},
            hover_name=C_NOMBRE,
            hover_data=[C_SELECCION, C_POSICION, C_GOLES, C_VALOR],
            opacity=0.7,
            title='Minutos jugados vs Calificación media (tamaño = valor de mercado)',
            labels={C_MIN: 'Minutos jugados', C_RATING: 'Calificación media'}
        )
        st.plotly_chart(fig_bub, width='stretch')

        # ---------- Sobre y infrarrendimiento ----------
        # Calificación esperada según el valor de mercado (recta sobre log del valor).
        # Residuo = calificación real - calificación esperada.
        pendiente, origen = np.polyfit(np.log(bub[C_VALOR]), bub[C_RATING], 1)
        bub['esperada'] = pendiente * np.log(bub[C_VALOR]) + origen
        bub['diferencia'] = bub[C_RATING] - bub['esperada']

        columnas = [C_NOMBRE, C_SELECCION, C_POSICION, C_MIN, C_VALOR, C_RATING, 'esperada', 'diferencia']

        c1, c2 = st.columns(2)
        c1.subheader("Sobrerrendimiento")
        c1.caption("Mejor calificación de la esperada para su valor")
        c1.dataframe(bub.nlargest(5, 'diferencia')[columnas])
        c2.subheader("Infrarrendimiento")
        c2.caption("Peor calificación de la esperada para su valor")
        c2.dataframe(bub.nsmallest(5, 'diferencia')[columnas])
    else:
        st.warning("No hay suficientes jugadores para los filtros seleccionados.")

# =========================================================
# APARTADO 7
# =========================================================
with tab7:
    st.header("Apartado 7 - Tarjetas por partido y ronda")

    AMARILLA = ['Yellow Card']
    ROJA = ['Red Card']

    # Identificamos amarillas y rojas dentro de eventos
    amarillas = eventos[eventos['tipo_evento'].isin(AMARILLA)]
    rojas = eventos[eventos['tipo_evento'].isin(ROJA)]

    # Contamos cuántas hay en cada partido
    n_amarillas = amarillas.groupby('index_partido').size().rename('amarillas')
    n_rojas = rojas.groupby('index_partido').size().rename('rojas')

    # Unimos con partidos; los partidos sin tarjetas cuentan como 0
    tabla = partidos.merge(n_amarillas, on='index_partido', how='left')
    tabla = tabla.merge(n_rojas, on='index_partido', how='left')
    tabla['amarillas'] = tabla['amarillas'].fillna(0).astype(int)
    tabla['rojas'] = tabla['rojas'].fillna(0).astype(int)

    opcion = st.radio('Tarjetas a contar', ['Todas', 'Solo amarillas', 'Solo rojas'], horizontal=True, key='radio_tarjetas')
    if opcion == 'Solo amarillas':
        tabla['n_tarjetas'] = tabla['amarillas']
    elif opcion == 'Solo rojas':
        tabla['n_tarjetas'] = tabla['rojas']
    else:
        tabla['n_tarjetas'] = tabla['amarillas'] + tabla['rojas']

    tabla['partido'] = tabla['seleccion_local'] + ' - ' + tabla['seleccion_visitante']

    orden_rondas = list(tabla.sort_values('index_partido')['ronda'].dropna().unique())

    fig_cajas = px.box(
        tabla,
        x='ronda',
        y='n_tarjetas',
        color='ronda',
        points='all',
        hover_name='partido',
        hover_data=['amarillas', 'rojas', 'n_tarjetas'],
        category_orders={'ronda': orden_rondas},
        title=f'Distribución del número de tarjetas por partido y ronda ({opcion.lower()})',
        labels={'ronda': 'Ronda', 'n_tarjetas': 'Tarjetas por partido'}
    )
    fig_cajas.update_traces(marker_size=7)
    fig_cajas.update_layout(showlegend=False)
    st.plotly_chart(fig_cajas, width='stretch')

    resumen = (tabla.groupby('ronda')['n_tarjetas']
               .agg(partidos='count', media='mean', mediana='median', maximo='max')
               .reindex(orden_rondas).round(2))
    st.dataframe(resumen)

# =========================================================
# APARTADO 8
# =========================================================
with tab8:
    st.header("Apartado 8 - Índice de Intervención Arbitral")

    TIPO_AMARILLA = ['Yellow Card']
    TIPO_ROJA = ['Red Card']
    TIPO_VAR = ['VAR Review']
    TIPO_GOL = ['Goal']
    C_ARBITRO = 'arbitro_partido'

    # Puntos de cada tipo de evento
    puntos = {}
    for t in TIPO_AMARILLA:
        puntos[t] = 1
    for t in TIPO_ROJA:
        puntos[t] = 3
    for t in TIPO_VAR:
        puntos[t] = 1
    for t in TIPO_GOL:
        puntos[t] = 0.2

    ev = eventos.copy()
    ev['puntos'] = ev['tipo_evento'].map(puntos).fillna(0)

    # Índice por partido (los partidos sin eventos puntuables valen 0)
    indice = ev.groupby('index_partido')['puntos'].sum().rename('indice')
    tabla = partidos.merge(indice, on='index_partido', how='left')
    tabla['indice'] = tabla['indice'].fillna(0)
    tabla['partido'] = tabla['seleccion_local'] + ' - ' + tabla['seleccion_visitante']

    with st.expander("Definición del índice"):
        st.write("Amarilla = 1 · Roja = 3 · VAR Review = 1 · Gol = 0,2 (suma por partido)")

    # ---------- Filtros ----------
    col1, col2 = st.columns(2)
    rondas_sel = col1.multiselect('Ronda', list(tabla.sort_values('index_partido')['ronda'].dropna().unique()), key='ronda_arb')
    todas_sel = sorted(pd.concat([tabla['seleccion_local'], tabla['seleccion_visitante']]).dropna().unique())
    selecciones_sel = col2.multiselect('Selección', todas_sel, key='sel_arb')

    filtrada = tabla.dropna(subset=[C_ARBITRO]).copy()
    if rondas_sel:
        filtrada = filtrada[filtrada['ronda'].isin(rondas_sel)]
    if selecciones_sel:
        filtrada = filtrada[filtrada['seleccion_local'].isin(selecciones_sel) | filtrada['seleccion_visitante'].isin(selecciones_sel)]

    # ---------- Gráfico: árbitro (Y), índice por partido (X) y media ----------
    if len(filtrada) > 0:
        medias = filtrada.groupby(C_ARBITRO)['indice'].mean().sort_values()
        orden_arbitros = list(medias.index)

        fig_arb = px.scatter(
            filtrada,
            x='indice',
            y=C_ARBITRO,
            hover_name='partido',
            hover_data=['ronda', 'indice'],
            category_orders={C_ARBITRO: orden_arbitros},
            title='Índice de intervención por partido y media por árbitro',
            labels={'indice': 'Índice de intervención', C_ARBITRO: 'Árbitro'}
        )
        fig_arb.update_traces(marker=dict(size=9, opacity=0.6))
        fig_arb.add_trace(go.Scatter(
            x=medias.values,
            y=medias.index,
            mode='markers',
            name='Media del árbitro',
            marker=dict(symbol='diamond', size=14, color='red', line=dict(width=1, color='black'))
        ))
        fig_arb.update_layout(height=max(400, 25 * len(orden_arbitros)))
        st.plotly_chart(fig_arb, width='stretch')

        resumen_arb = (filtrada.groupby(C_ARBITRO)['indice']
                       .agg(partidos='count', media='mean', maximo='max')
                       .sort_values('media', ascending=False).round(2))
        st.dataframe(resumen_arb)
    else:
        st.warning("No hay partidos para los filtros seleccionados.")

    # ---------- Por selección: árbitros más y menos severos ----------
    st.subheader("Árbitros más y menos severos por selección")

    # Cada partido aparece dos veces: una por cada selección que lo juega
    local = tabla[['index_partido', 'seleccion_local', C_ARBITRO, 'indice', 'partido']].rename(columns={'seleccion_local': 'seleccion'})
    visitante = tabla[['index_partido', 'seleccion_visitante', C_ARBITRO, 'indice', 'partido']].rename(columns={'seleccion_visitante': 'seleccion'})
    largo = pd.concat([local, visitante]).dropna(subset=['seleccion', C_ARBITRO])

    por_sel_arb = largo.groupby(['seleccion', C_ARBITRO])['indice'].agg(partidos='count', media='mean').reset_index()

    seleccion_elegida = st.selectbox('Selección', todas_sel, key='sel_arb_detalle')
    detalle = por_sel_arb[por_sel_arb['seleccion'] == seleccion_elegida].sort_values('media', ascending=False)

    if len(detalle) > 0:
        mas_severos = detalle[detalle['media'] == detalle['media'].max()][C_ARBITRO].tolist()
        menos_severos = detalle[detalle['media'] == detalle['media'].min()][C_ARBITRO].tolist()
        c1, c2 = st.columns(2)
        c1.metric('Más severo (índice más alto)', ", ".join(mas_severos))
        c2.metric('Menos severo (índice más bajo)', ", ".join(menos_severos))
        st.dataframe(detalle[[C_ARBITRO, 'partidos', 'media']].round(2))

    # ---------- Coincidencias entre selecciones ----------
    with st.expander("Coincidencias: árbitros que son los más/menos severos en varias selecciones"):
        mas_lista = []
        menos_lista = []
        for sel in por_sel_arb['seleccion'].unique():
            sub = por_sel_arb[por_sel_arb['seleccion'] == sel]
            if len(sub) < 2:
                continue   # con un solo árbitro no hay comparación
            mas_lista.extend(sub[sub['media'] == sub['media'].max()][C_ARBITRO].tolist())
            menos_lista.extend(sub[sub['media'] == sub['media'].min()][C_ARBITRO].tolist())

        c1, c2 = st.columns(2)
        c1.write("Veces que aparece como el más severo")
        c1.dataframe(pd.Series(mas_lista).value_counts().rename('selecciones'))
        c2.write("Veces que aparece como el menos severo")
        c2.dataframe(pd.Series(menos_lista).value_counts().rename('selecciones'))

#streamlit run Javier_y_Ramon_Bloque2.py
