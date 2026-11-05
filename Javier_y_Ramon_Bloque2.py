import pandas as pd
import plotly.express as px
import streamlit as st

# Cargamos los datos
partidos = pd.read_excel('partidosWC26.xlsx')
eventos = pd.read_excel('eventosWC26.xlsx')

st.title("Bloque 2 - Mundial 2026")

# Creamos dos pestañas para separar los ejercicios
tab1, tab2, tab3 = st.tabs([
    "Apartado 1 - Francia vs Inglaterra",
    "Apartado 2 - Heatmap",
    "Apartado 3 - Eventos por selección"
])
#streamlit run Javier_y_Ramon_Bloque2.py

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



