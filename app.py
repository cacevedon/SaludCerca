"""
SaludCerca · versión Streamlit
================================
Encuentra el centro de salud con servicio de urgencia más cercano.
Autoría: Cristian Acevedo, Rodrigo Gómez y Marcelo Araya.

Versión 2 (diciembre 2026) — mejoras tras la retroalimentación de la Solemne 1:
  1. Ya no se afirma "abierto ahora": se habla de "servicio de urgencia".
  2. Aviso permanente para llamar al SAMU 131 ante riesgo vital.
  3. Tiempos y distancias rotulados como estimados.
  4. Explicación de la diferencia entre ubicación GPS y búsqueda por comuna.
  5. Los centros sin urgencia se marcan como "horario hábil estimado".

Versión 3 (diciembre 2026) — ajustes tras la validación con 10 usuarios externos:
  6. Se elimina la regla interna que daba por "abierto" a todo centro con urgencia
     (observación docente; un usuario no supo si el centro estaba abierto o cerrado).
  7. Botón propio para llamar al 131: 4 de 10 personas no lo nombraron (dijeron "SAPU" u otro).
  8. Advertencia en lenguaje simple junto al resultado: "no confirma que te atiendan,
     llama antes de ir" (solo 5 de 10 entendió que la web no garantiza atención).
  9. "Aprox." dentro de la cifra de tiempo (solo 6 de 10 lo entendió como aproximado)
     y aviso para quien no tiene cómo trasladarse (usuario en silla de ruedas).
 10. Botones con verbos claros: "Llamar al centro" y "Ver ruta en el mapa"; llamar es la
     acción principal porque leer mapas fue la barrera más citada por personas mayores.
 11. Ayuda para el permiso de ubicación del teléfono y letra más grande.
"""

from __future__ import annotations

import datetime as dt
import math

import pandas as pd
import requests
import streamlit as st
from streamlit_js_eval import get_geolocation
import gspread
from google.oauth2.service_account import Credentials

# --------------------------------------------------------------------------
# Configuración general
# --------------------------------------------------------------------------
RESOURCE_ID = "2c44d782-3365-44e3-aefb-2c8b8363a1bc"
API_URL = "https://datos.gob.cl/api/3/action/datastore_search"

AZUL = "#1B3A5C"
TINTA = "#132A42"
ORO = "#C6A15B"
PAPEL = "#F7F5F0"
GRIS = "#5B6B7A"

TIPOS_CORTOS = {
    "Servicio de Atención Primaria de Urgencia (SAPU)": "SAPU",
    "Servicio de Atención Primaria de Urgencia de Alta Resolutividad (SAR)": "SAR",
    "Servicio de Urgencia Rural (SUR)": "SUR",
    "Centro de Salud Familiar (CESFAM)": "CESFAM",
    "Centro Comunitario de Salud Familiar (CECOSF)": "CECOSF",
    "Posta de Salud Rural (PSR)": "Posta rural",
    "Centro de Salud Privado": "Centro privado",
    "Centro Diagnóstico y Tratamiento Privado": "Centro diagnóstico",
    "Centro Comunitario de Salud Mental (COSAM)": "COSAM",
    "Sala Externa de Toma de Muestras (SETM)": "Toma de muestras",
    "Unidad de Procedimientos Móvil": "Unidad móvil",
    "Unidad de Salud Funcionarios": "Unidad de salud",
    "Dirección Servicio de Salud": "Dirección SS",
    "Programa de Reparación y Atención Integral de Salud (PRAIS)": "PRAIS",
    "Centro de Diálisis": "Centro de diálisis",
    "Laboratorio Clínico": "Laboratorio",
    "Clínica Dental": "Clínica dental",
    "Centro de Especialidades": "Especialidades",
    "Centro de Especialidades de Atención Primaria (CEAP)": "Especialidades APS",
    "Centro Corporación para la Nutrición Infantil (CONIN)": "CONIN",
    "Centro de Rehabilitación": "Rehabilitación",
    "Centro de Salud Comunitario para Personas con Demencia": "Demencia",
    "Centro de Regulación Médica de las Urgencias (SAMU)": "Regulador SAMU",
    "Consultorio General Rural (CGR)": "Consultorio rural",
    "Consultorio General Urbano (CGU)": "Consultorio urbano",
    "Centro de Salud Comunitario": "Centro comunitario",
    "Centro de Regulación Médica de las Urgencias": "Regulador SAMU",
}

st.set_page_config(
    page_title="Centro de Salud con Urgencia más cercano",
    page_icon="🏥",
    layout="centered",
)

# --------------------------------------------------------------------------
# LÓGICA DEL CONTADOR CON GOOGLE SHEETS
# --------------------------------------------------------------------------
@st.cache_resource
def get_gspread_client():
    scopes = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_dict = st.secrets["gcp_service_account"]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)


def registrar_visita_gspread() -> tuple[int, str | None]:
    """Retorna (número_visitas, mensaje_error)."""
    if "ya_visito" in st.session_state:
        return st.session_state["contador_actual"], st.session_state.get("error_contador")

    try:
        client = get_gspread_client()
        if client is None:
            raise Exception("No se pudo autenticar con Google Sheets.")

        sh = client.open_by_url(st.secrets["gsheets"]["spreadsheet_url"])
        worksheet = sh.sheet1

        valor_actual_str = worksheet.acell("A1").value
        visitas = int(valor_actual_str) if valor_actual_str else 32
        visitas += 1
        worksheet.update("A1", [[str(visitas)]])

        st.session_state["ya_visito"] = True
        st.session_state["contador_actual"] = visitas
        st.session_state["error_contador"] = None
        return visitas, None

    except Exception as e:
        st.session_state["ya_visito"] = True
        st.session_state["contador_actual"] = 32
        st.session_state["error_contador"] = str(e)
        return 32, str(e)


num_visitas, error_contador = registrar_visita_gspread()
num_visitas_str = f"{num_visitas:,}".replace(",", ".")

# --------------------------------------------------------------------------
# CSS: Botones Gigantes y Textos Legibles
# --------------------------------------------------------------------------
st.markdown(
    f"""
    <style>
    .stApp {{ background-color: {PAPEL} !important; }}
    h1, h2, h3, p, label {{ font-family: system-ui, -apple-system, sans-serif !important; color: {TINTA} !important; }}

    .contador {{ text-align: center; font-size: 0.9rem; color: {GRIS} !important; margin-bottom: 1rem; font-weight: 600; letter-spacing: 0.5px; }}
    .cabecera {{ text-align: center; margin-bottom: 1.5rem; }}
    .cabecera h1 {{ font-size: 1.8rem; line-height: 1.2; color: {AZUL} !important; font-weight: 800; }}

    div.stButton > button:first-child {{
        height: 100px; width: 100%; background-color: #E3F2FD !important;
        border: 3px dashed {AZUL} !important; border-radius: 16px !important;
        color: {AZUL} !important; font-size: 1.3rem !important; font-weight: bold !important;
    }}
    div.stButton > button:first-child:hover {{ background-color: #BBDEFB !important; }}

    div[data-testid="stToggle"] {{ background-color: #FFF3E0; padding: 1rem; border-radius: 12px; border: 2px solid #F57C00; margin-bottom: 1.5rem; }}
    div[data-testid="stToggle"] label p {{ font-size: 1.2rem !important; font-weight: 800 !important; color: #E65100 !important; }}

    .tarjeta-principal {{ background: #FFFFFF; border: 3px solid {ORO}; border-radius: 16px; padding: 1.5rem; margin-bottom: 1.5rem; text-align: center; }}
    .tarjeta-principal h2 {{ font-size: 1.8rem; margin: 0 0 0.5rem 0; color: {AZUL} !important; line-height: 1.2; }}
    .tarjeta-principal .dir {{ font-size: 1.2rem; color: {TINTA} !important; margin-bottom: 1rem; }}
    .tarjeta-principal .distancia {{ font-size: 1.4rem; font-weight: bold; color: {ORO} !important; margin-bottom: 0.3rem; }}
    .tarjeta-principal .nota {{ font-size: 0.95rem; color: {GRIS} !important; margin: 0; }}

    .btn-accion {{ display: flex; align-items: center; justify-content: center; width: 100%; padding: 1.2rem; margin-bottom: 1rem; border-radius: 12px; font-size: 1.5rem; font-weight: bold; text-decoration: none !important; color: #FFFFFF !important; box-shadow: 0 4px 10px rgba(0,0,0,0.2); }}
    .btn-llamar {{ background-color: #2E7D32 !important; }}
    .btn-ruta {{ background-color: {AZUL} !important; }}

    .stApp p, .stApp li, .stApp label {{ font-size: 1.1rem; }}
    .btn-131 {{ background-color: #C62828 !important; }}
    .aviso-simple {{ background: #FFEBEE; border: 2px solid #C62828; border-radius: 12px; padding: 0.9rem 1rem; margin-bottom: 1rem; font-size: 1.15rem; color: #7F1D1D !important; text-align: center; line-height: 1.4; }}
    .stCheckbox label {{ font-size: 1.1rem !important; font-weight: bold !important; color: {AZUL} !important; }}
    #MainMenu, footer, header {{visibility: hidden;}}
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------------------------------
# Lógica de Datos (Catastro MINSAL)
# --------------------------------------------------------------------------
@st.cache_data(ttl=60 * 60 * 12, show_spinner=False)
def cargar_catastro() -> tuple[pd.DataFrame, str]:
    registros: list[dict] = []
    offset = 0
    total = None
    while True:
        respuesta = requests.get(
            API_URL,
            params={"resource_id": RESOURCE_ID, "limit": 1000, "offset": offset},
            timeout=40,
        )
        respuesta.raise_for_status()
        resultado = respuesta.json()["result"]
        if total is None:
            total = resultado["total"]
        lote = resultado["records"]
        if not lote:
            break
        registros.extend(lote)
        offset += len(lote)
        if offset >= total:
            break

    df = pd.DataFrame(registros)
    df = _normalizar(df)
    sello = ahora_en_chile().strftime("%d-%m-%Y %H:%M")
    return df, sello


def _normalizar(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["EstadoFuncionamiento"] = df["EstadoFuncionamiento"].fillna("").str.lower()
    df = df[df["EstadoFuncionamiento"].str.contains("vigente")]
    df["urgencia"] = df["TieneServicioUrgencia"].fillna("").str.strip().str.upper().eq("SI")
    df["lat"] = pd.to_numeric(df["Latitud"], errors="coerce")
    df["lon"] = pd.to_numeric(df["Longitud"], errors="coerce")
    df = df.dropna(subset=["lat", "lon"])
    df = df[df["lat"].between(-56.9, -17.0) & df["lon"].between(-76.9, -66.0)]

    partes = (
        df["TipoViaGlosa"].fillna("").str.strip() + " "
        + df["NombreVia"].fillna("").str.strip() + " "
        + df["Numero"].fillna("").astype(str).str.strip()
    )
    df["direccion"] = partes.str.replace(r"\s+", " ", regex=True).str.strip()
    df["fono"] = df["TelefonoMovil_TelefonoFijo"].fillna("").astype(str).str.replace(r"[^0-9]", "", regex=True)
    df["comuna"] = df["ComunaGlosa"].fillna("").str.strip()
    df["nombre"] = df["EstablecimientoGlosa"].fillna("").str.strip()
    return df[df["nombre"].ne("")].reset_index(drop=True)


def ahora_en_chile() -> dt.datetime:
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/Santiago"))
    except Exception:
        return dt.datetime.utcnow() - dt.timedelta(hours=4)


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radio = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    return 2 * radio * math.asin(math.sqrt(a))


def formato_km(km: float) -> str:
    if km < 1:
        return f"{round(km * 1000)} m"
    return f"{km:.1f} km".replace(".", ",")


def tiempo_auto(km: float) -> str:
    minutos = round(km / 45 * 60) + 2
    if minutos < 60:
        return f"aprox. {minutos} min en auto"
    return f"aprox. {minutos // 60} h {minutos % 60} min en auto"


# --------------------------------------------------------------------------
# INTERFAZ PRINCIPAL
# --------------------------------------------------------------------------
if error_contador:
    st.error(f"⚠️ Error de conexión con el contador: {error_contador}")

st.markdown(f'<div class="contador">Eres el usuario número {num_visitas_str} del sistema</div>', unsafe_allow_html=True)

st.markdown(
    """
    <div class="cabecera">
        <p>Datos Abiertos de Salud · Chile</p>
        <h1>Centro de Salud con servicio de Urgencia más cercano</h1>
        <p>Para ti o para un familiar: dónde atenderse en una urgencia.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# MEJORA 2 (v2) y 7 (v3): aviso permanente + botón directo al 131
st.warning(
    "🚑 **Si es grave, llama al 131 (SAMU, ambulancia).** "
    "Esta web te muestra el centro de urgencia más cercano, "
    "pero **no confirma** que te puedan atender en este momento."
)
st.markdown('<a href="tel:131" class="btn-accion btn-131">🚑 LLAMAR AL 131 (SAMU)</a>', unsafe_allow_html=True)

try:
    with st.spinner("Buscando centros de salud..."):
        df, sello = cargar_catastro()
except Exception:
    st.error("Error de conexión. Revisa tu internet.")
    st.stop()

origen = None
if "gps_activado" not in st.session_state:
    st.session_state["gps_activado"] = False

if not st.session_state["gps_activado"]:
    if st.button("📍 TOCA AQUÍ PARA ACTIVAR TU LOCALIZACIÓN", use_container_width=True):
        st.session_state["gps_activado"] = True
        st.rerun()
    # MEJORA 4: explicar cuándo usar cada forma de búsqueda
    st.caption("✅ Recomendado: tu ubicación da el resultado más preciso. "
               "Si el teléfono pregunta, toca «Permitir» (y «Precisa» si aparece).")

if st.session_state["gps_activado"]:
    loc = get_geolocation()
    if loc and "coords" in loc:
        lat = loc["coords"]["latitude"]
        lon = loc["coords"]["longitude"]
        origen = (lat, lon, "Tu ubicación actual")
        st.success("📍 ¡Ubicación encontrada!")
    else:
        st.info("Buscando señal GPS... Acepta el permiso del navegador.")
        if st.button("Cancelar y buscar por comuna"):
            st.session_state["gps_activado"] = False
            st.rerun()

if origen is None and not st.session_state["gps_activado"]:
    st.markdown("<p style='text-align:center; font-size: 1.2rem; margin-top: 1rem;'>O busca por comuna:</p>", unsafe_allow_html=True)
    comunas = sorted(df["comuna"].unique())
    comuna_sel = st.selectbox(
        "Comuna",
        comunas,
        index=comunas.index("Santiago") if "Santiago" in comunas else 0,
        label_visibility="collapsed",
    )
    # MEJORA 4: advertir que la comuna es una aproximación
    st.caption(
        "ℹ️ La búsqueda por comuna es aproximada: usa el punto central de la comuna, "
        "no tu ubicación exacta. Úsala si no quieres o no puedes compartir tu ubicación."
    )
    del_lugar = df[df["comuna"] == comuna_sel]
    if not del_lugar.empty:
        origen = (float(del_lugar["lat"].mean()), float(del_lugar["lon"].mean()), f"Comuna de {comuna_sel}")

if origen is not None:
    lat0, lon0, _ = origen

    # MEJORA 6 (v3): sin regla interna de "abierto"; solo se filtra por el dato oficial
    incluir_todos = st.toggle("🟢 Incluir centros sin urgencia (CESFAM, etc.; suelen atender en horario hábil)", value=False)

    if incluir_todos:
        candidatos = df.copy()
    else:
        candidatos = df[df["urgencia"]].copy()

    if not candidatos.empty:
        candidatos["km"] = [distancia_km(lat0, lon0, la, lo) for la, lo in zip(candidatos["lat"], candidatos["lon"])]
        candidatos = candidatos[candidatos["km"] <= 50].sort_values("km")

    if candidatos.empty:
        if incluir_todos:
            st.error("No encontramos centros a menos de 50 km. Llama al SAMU (131).")
        else:
            st.error("No encontramos centros con servicio de urgencia a menos de 50 km. Activa la casilla de arriba para ampliar la búsqueda o llama al SAMU (131).")
    else:
        st.markdown("<hr style='margin: 1.5rem 0; border: 1px solid #E4E1D9;'>", unsafe_allow_html=True)
        primero = candidatos.iloc[0]
        etiqueta = "Con servicio de urgencia" if primero["urgencia"] else "Sin urgencia · suele atender en horario hábil"

        # MEJORA 1 y 3: sin "abierto ahora" y con estimaciones rotuladas
        st.markdown(
            f"""
            <div class="tarjeta-principal">
                <h2>{primero['nombre']}</h2>
                <p class="dir">📍 {primero['direccion'] or 'Sin dirección'} · {primero['comuna']}</p>
                <p class="distancia">A {formato_km(primero['km'])} ({tiempo_auto(primero['km'])})</p>
                <p class="nota">{etiqueta} · Distancia en línea recta; el tiempo es aproximado y la ruta real puede variar.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # MEJORA 8 y 9 (v3): advertencia en lenguaje simple junto al resultado
        st.markdown(
            '<div class="aviso-simple">⚠️ Esta web <b>no confirma</b> que te atiendan ahora. '
            '<b>Llama al centro antes de ir.</b><br>Si no tienes cómo trasladarte, llama al 131.</div>',
            unsafe_allow_html=True,
        )

        if primero["fono"]:
            st.markdown(f'<a href="tel:+56{primero["fono"]}" class="btn-accion btn-llamar">📞 LLAMAR AL CENTRO</a>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="btn-accion" style="background-color: #9E9E9E !important;">📞 SIN TELÉFONO</div>', unsafe_allow_html=True)

        st.markdown(
            f'<a href="https://www.google.com/maps/dir/?api=1&destination={primero["lat"]},{primero["lon"]}" target="_blank" class="btn-accion btn-ruta">🗺️ VER RUTA EN EL MAPA</a>',
            unsafe_allow_html=True,
        )

        st.markdown("<br>", unsafe_allow_html=True)
        ver_mas = st.checkbox("👇 Mostrar otros centros cercanos")
        if ver_mas:
            for _, fila in candidatos.iloc[1:6].iterrows():
                tipo = "Urgencia" if fila["urgencia"] else "Sin urgencia"
                st.markdown(
                    f"""
                    <div style="background: #FFFFFF; border: 1px solid #D1D5DB; border-radius: 12px; padding: 1rem; margin-bottom: 0.5rem; margin-top: 1rem;">
                        <h4 style="margin: 0 0 0.3rem 0; font-size: 1.2rem; color: {TINTA} !important;">{fila['nombre']}</h4>
                        <p style="margin: 0; font-size: 1rem; color: {GRIS} !important;">📍 {fila['comuna']} · A {formato_km(fila['km'])} (aprox.) · {tipo}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                c1, c2 = st.columns(2)
                with c1:
                    if fila["fono"]:
                        st.markdown(
                            f'<a href="tel:+56{fila["fono"]}" class="btn-accion btn-llamar" style="font-size: 1rem !important; padding: 0.8rem; margin-bottom: 0.5rem;">📞 Llamar</a>',
                            unsafe_allow_html=True,
                        )
                with c2:
                    st.markdown(
                        f'<a href="https://www.google.com/maps/dir/?api=1&destination={fila["lat"]},{fila["lon"]}" target="_blank" class="btn-accion btn-ruta" style="font-size: 1rem !important; padding: 0.8rem; margin-bottom: 0.5rem;">🗺️ Ruta</a>',
                        unsafe_allow_html=True,
                    )

st.markdown("<br><br>", unsafe_allow_html=True)
with st.expander("ℹ️ Acerca de SaludCerca"):
    st.markdown(
        """
        **SaludCerca · versión Streamlit**

        Encuentra el centro de salud con servicio de urgencia más cercano.

        Los datos se descargan desde la API de Datos Abiertos del Gobierno de Chile
        (catastro de establecimientos de salud del MINSAL) y se limpian en memoria.
        No hay base de datos ni almacenamiento de datos personales.

        **Versión 3:** ajustada tras probarla con 10 personas externas (8 de 60 años o más).

        **Importante:** SaludCerca no confirma en tiempo real si un centro está atendiendo.
        Las distancias son en línea recta y los tiempos de viaje son estimaciones.
        No reemplaza la orientación médica: ante riesgo vital, llama al SAMU 131.

        **Autoría:** Cristian Acevedo, Rodrigo Gómez y Marcelo Araya.
        """
    )
st.caption(f"Actualizado: {sello} | Fuente: Datos Abiertos MINSAL")
