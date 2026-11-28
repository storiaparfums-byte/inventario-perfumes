import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import pypdf
import re
import io
import os
import urllib.parse
import json
import base64

import sqlalchemy as sa
from sqlalchemy import text

# Librerías para generación de PDF profesional
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# ---------------------------------------------------------
# Configuración inicial de la página
# ---------------------------------------------------------
st.set_page_config(
    page_title="STORIA PARFUMS",
    page_icon="🎄",
    layout="wide",
    initial_sidebar_state="expanded"
)

URL_CATALOGO_PUBLICO = "https://storiaparfums.streamlit.app"
RUTA_GIFT_CARD_LOCAL = "gift_card_storia.jpg"

# ---------------------------------------------------------
# DICCIONARIO DE SOCIOS, ZONAS Y WHATSAPP DIRECTOS
# ---------------------------------------------------------
USUARIOS_SOCIOS = {
    "Franco Navarrete": "41004368",
    "Sebastián Agüero": "38473626",
    "Tomás Cubillos": "95113521"
}

SOCIOS_WHATSAPP = {
    "Franco Navarrete": "5492613350949",
    "Sebastián Agüero": "5492615913895",
    "Tomás Cubillos": "5492616621668"
}

SOCIOS_ZONAS = {
    "Tomás Cubillos": "Centro - Las Heras",
    "Sebastián Agüero": "Luján de Cuyo - Godoy Cruz",
    "Franco Navarrete": "Guaymallén - Godoy Cruz"
}

SOCIOS = list(USUARIOS_SOCIOS.keys())
ESTADOS = ["En Stock", "A pedido", "Agotado"]
GENEROS = ["Unisex", "Hombre", "Mujer"]

CATEGORIAS = [
    "", 
    "Maison Alhambra", "Lattafa", "Armaf", "Al Haramain", "Rasasi", 
    "French Avenue", "Afnan", "Al Wataniah", "Zimaya", "Bharara", 
    "Orientica", "Matin Martin", "Rayhaan", "Paris Corner", "Borouj", 
    "Victoria's Secret", "Nicho", "Diseñador", "Árabe"
]

CLAVE_ADMIN_MASTER = "1234"

BANNER_DEFAULT_BASE64 = (
    "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD/4QAuRXhpZgAATU0AKgAAAAgAAkAAAwABAAEAAAA"
    "EAAAAAwABAAAAEAAAAAEAAwABAAAAEAAAAAEGAwABAAAAAQAAABgDAgABAAAAAQAAAEgGAwABAAAAAQAAAA"
    "gGAwABAAAAAQAAABwGAwABAAAAAQAAAK6BAgAOAAAALAAAAKIAAwABAAAAAQAAAH8AAwABAAAAAQAAAHIA"
    "AwABAAAAAQAAAH8AAwABAAAAAQAAAHMAAwABAAAAAQAAAAAAAwABAAAAAQAAAAAAAAAAAAAA"
)

# ---------------------------------------------------------
# CONEXIÓN A SUPABASE (POOLER - PUERTO 6543)
# ---------------------------------------------------------
try:
    db_user = "postgres.rkdxwdpytervrptqovxd"
    db_password = "nvUqLofOvZAiRtmq"
    db_host = "aws-0-us-west-2.pooler.supabase.com"
    db_port = "6543"
    db_name = "postgres"

    DATABASE_URL = f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

    @st.cache_resource
    def get_engine():
        return sa.create_engine(DATABASE_URL, pool_pre_ping=True)

    def execute_query(query, params=None):
        engine = get_engine()
        with engine.begin() as conn:
            if "?" in query and "%s" not in query:
                query = query.replace("?", "%s")
            conn.execute(text(query), params if params is not None else {})
        st.cache_data.clear()

    def fetch_df(query, params=None):
        engine = get_engine()
        if "?" in query and "%s" not in query:
            query = query.replace("?", "%s")
        with engine.connect() as conn:
            return pd.read_sql(text(query), conn, params=params if params else None)

except Exception as e:
    st.error(f"Error al conectar con la base de datos: {e}")
    st.stop()

# ---------------------------------------------------------
# FUNCIONES AUXILIARES
# ---------------------------------------------------------
def redondear_monto(monto, base=100):
    try:
        val = float(monto)
        return round(val / base) * base
    except (ValueError, TypeError):
        return 0.0

def fmt_ars(monto):
    try:
        return f"${int(round(float(monto))):,}".replace(",", ".") + " ARS"
    except (ValueError, TypeError):
        return "$0 ARS"

def limpiar_int_ml(val, defecto=100):
    try:
        if isinstance(val, bytes):
            val = val.decode('utf-8', errors='ignore')
        val_clean = re.sub(r'[^\d]', '', str(val))
        res = int(val_clean) if val_clean else defecto
        return max(10, res)
    except Exception:
        return max(10, defecto)

def formatear_celular_wa(numero_str):
    if not numero_str:
        return ""
    num = re.sub(r'[^\d]', '', str(numero_str))
    if not num:
        return ""
    if num.startswith("549"):
        return num
    if num.startswith("54") and not num.startswith("549"):
        num = num[2:]
    if num.startswith("0"):
        num = num[1:]
    if num.startswith("26115"):
        num = "261" + num[5:]
    elif num.startswith("15"):
        num = num[2:]
    if not num.startswith("549"):
        num = "549" + num
    return num

def renderizar_imagen_producto(img_val):
    if pd.isnull(img_val):
        return False
    raw = str(img_val).strip()
    if not raw:
        return False
    try:
        if raw.startswith("data:image") and "," in raw:
            _, encoded = raw.split(",", 1)
            st.image(base64.b64decode(encoded), use_container_width=True)
            return True
        st.image(raw, use_container_width=True)
        return True
    except Exception:
        return False

# ---------------------------------------------------------
# ESTILOS CSS (EDICIÓN NAVIDEÑA DORADO, BORGOÑA & GUIRNALDAS)
# ---------------------------------------------------------
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600&display=swap');

    .stApp {
        background-color: #FAF8F5 !important;
        color: #3A2E2B !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
    }

    h1, h2, h3, h4 {
        color: #6E2332 !important;
        font-weight: 300 !important;
        letter-spacing: 2px !important;
    }

    p, span, label, div {
        color: #3A2E2B;
    }

    [data-testid="stMetricValue"] {
        color: #6E2332 !important;
        font-size: 1.6rem !important;
        font-weight: 400 !important;
    }

    [data-testid="stMetricLabel"] {
        color: #7A5C47 !important;
        font-size: 0.85rem !important;
    }

    /* Guirnalda de luces cálidas y doradas */
    .holiday-garland {
        display: flex;
        justify-content: space-around;
        align-items: center;
        padding: 6px 14px 12px 14px;
        margin: 4px auto 14px auto;
        max-width: 760px;
        border-top: 2px solid rgba(197, 155, 39, 0.45);
        border-radius: 50% 50% 0 0 / 16px 16px 0 0;
    }

    .bulb {
        width: 10px;
        height: 14px;
        border-radius: 50%;
        display: inline-block;
        animation: warmGlow 2.4s infinite ease-in-out;
    }

    .bulb-gold {
        background-color: #E5B93C;
        box-shadow: 0 0 10px rgba(229, 185, 60, 0.85);
        animation-delay: 0s;
    }

    .bulb-burgundy {
        background-color: #9E2A3B;
        box-shadow: 0 0 9px rgba(158, 42, 59, 0.65);
        animation-delay: 0.6s;
    }

    .bulb-warm {
        background-color: #F6D87E;
        box-shadow: 0 0 10px rgba(246, 216, 126, 0.9);
        animation-delay: 1.2s;
    }

    @keyframes warmGlow {
        0%, 100% { opacity: 0.55; transform: translateY(0px) scale(0.95); }
        50% { opacity: 1; transform: translateY(1px) scale(1.08); }
    }

    .perfume-card {
        background-color: #FFFFFF !important;
        border: 1px solid #E5D4B3 !important;
        border-top: 4px solid #C59B27 !important;
        padding: 24px;
        border-radius: 16px;
        margin-bottom: 20px;
        box-shadow: 0 10px 30px rgba(110, 35, 50, 0.05);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
        text-align: center;
        position: relative;
    }

    .perfume-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 15px 40px rgba(110, 35, 50, 0.10);
        border-color: #C59B27 !important;
    }

    .giftcard-box {
        background: linear-gradient(145deg, #FFFDF9, #F9F2E4) !important;
        border: 1.5px solid #C59B27 !important;
        border-radius: 18px;
        padding: 22px;
        margin-bottom: 18px;
        box-shadow: 0 10px 28px rgba(197, 155, 39, 0.14);
    }

    .perfume-title {
        color: #2C2220 !important;
        font-size: 1.2rem;
        font-weight: 500;
        margin-bottom: 8px;
        letter-spacing: 0.5px;
    }

    .perfume-badge {
        background-color: #FBF6EC !important;
        color: #6E2332 !important;
        font-size: 0.7rem;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 500;
        display: inline-block;
        margin-bottom: 10px;
        letter-spacing: 1px;
        border: 1px solid #D4AF37;
    }

    .badge-genero {
        background-color: #F9F0F2 !important;
        color: #6E2332 !important;
        border: 1px solid #D8B4BC;
    }

    .perfume-notes {
        color: #7A5C47 !important;
        font-size: 0.8rem;
        font-style: italic;
        margin-top: 6px;
        margin-bottom: 12px;
    }

    .perfume-price {
        color: #6E2332 !important;
        font-weight: 600;
        font-size: 1.05rem;
        letter-spacing: 0.5px;
    }

    .stock-badge-green {
        color: #2E7D32 !important;
        font-size: 0.8rem;
        font-weight: 500;
    }

    .stock-badge-red {
        color: #8E2430 !important;
        font-size: 0.8rem;
        font-weight: 500;
    }

    .stImage > img {
        max-height: 240px !important;
        width: 100% !important;
        object-fit: cover !important;
        margin: 0 auto !important;
        display: block !important;
        border-radius: 12px !important;
        background-color: #FAF8F5 !important;
        border: 1px solid #E5D4B3 !important;
        box-shadow: 0 10px 30px rgba(110, 35, 50, 0.08);
    }

    .giftcard-img-wrap .stImage > img {
        max-height: 380px !important;
        object-fit: contain !important;
    }

    .stButton>button {
        background-color: #6E2332 !important;
        color: #FFFFFF !important;
        font-weight: 400 !important;
        border-radius: 30px !important;
        border: 1px solid #C59B27 !important;
        padding: 10px 24px !important;
        transition: all 0.3s ease;
        width: 100%;
        letter-spacing: 1px;
        font-size: 0.85rem;
        box-shadow: 0 4px 15px rgba(110, 35, 50, 0.18);
    }

    .stButton>button p, .stButton>button span, .stButton>button div {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    .stButton>button:hover {
        background-color: #8B2E41 !important;
        box-shadow: 0 6px 20px rgba(197, 155, 39, 0.28);
    }

    .btn-whatsapp {
        display: block;
        background-color: #25D366;
        color: white !important;
        text-align: center;
        padding: 11px;
        border-radius: 30px;
        font-weight: 500;
        text-decoration: none;
        margin-bottom: 10px;
        font-size: 0.85rem;
        letter-spacing: 0.5px;
        box-shadow: 0 4px 15px rgba(37, 211, 102, 0.2);
        transition: background-color 0.2s ease;
    }
    .btn-whatsapp:hover {
        background-color: #1EBE57;
    }

    section[data-testid="stSidebar"] {
        background-color: #F4EFE8 !important;
        border-right: 1px solid #DFC99B;
    }

    .stTextInput input, .stNumberInput input, div[data-baseweb="select"] > div, div[data-baseweb="base-input"] {
        background-color: #FFFFFF !important;
        color: #3A2E2B !important;
        -webkit-text-fill-color: #3A2E2B !important;
        border: 1px solid #DFC99B !important;
        border-radius: 12px !important;
    }

    div[data-baseweb="tag"] {
        background-color: #F9F0F2 !important;
        color: #6E2332 !important;
    }
    div[data-baseweb="tag"] span {
        color: #6E2332 !important;
    }

    li[role="option"] div {
        color: #3A2E2B !important;
    }

    .cart-indicator-box {
        background: linear-gradient(135deg, #6E2332, #3A141C);
        color: #FFFFFF !important;
        padding: 16px 24px;
        border-radius: 14px;
        border: 1px solid #D4AF37;
        margin-bottom: 24px;
        box-shadow: 0 10px 30px rgba(110, 35, 50, 0.22);
        letter-spacing: 0.5px;
    }
    .cart-indicator-box * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    /* Optimización de rendimiento en celulares */
    @media (max-width: 768px) {
        .perfume-card, .giftcard-box, .stImage > img {
            box-shadow: 0 3px 10px rgba(110, 35, 50, 0.06) !important;
            transition: none !important;
        }
        .perfume-card:hover {
            transform: none !important;
        }
        .bulb {
            animation: none !important;
        }
    }
    </style>
""", unsafe_allow_html=True)

COLOR_BG_PDF = colors.HexColor("#6E2332")
COLOR_GOLD_PDF = colors.HexColor("#C59B27")

# ---------------------------------------------------------
# INICIALIZACIÓN DE TABLAS EN SUPABASE
# ---------------------------------------------------------
@st.cache_resource
def init_db():
    engine = get_engine()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS stock (
                id SERIAL PRIMARY KEY,
                nombre TEXT UNIQUE,
                nombre_comercial TEXT DEFAULT '',
                tipo TEXT,
                genero TEXT DEFAULT 'Unisex',
                capacidad_ml INTEGER DEFAULT 100,
                botellas_100ml_cerradas INTEGER DEFAULT 0,
                ml_disponibles_abiertos INTEGER DEFAULT 0,
                decants_10ml_preparados INTEGER DEFAULT 0,
                costo_usd REAL DEFAULT 0.0,
                margen_100ml_custom REAL,
                estado TEXT DEFAULT 'A pedido',
                socio_asignado TEXT DEFAULT '',
                monto_senado_ars REAL DEFAULT 0.0,
                cliente_senado TEXT DEFAULT '',
                notas_olfativas TEXT DEFAULT '',
                imagen_url TEXT DEFAULT '',
                destacado_portada BOOLEAN DEFAULT FALSE
            )
        '''))

        columnas_a_verificar = [
            ("nombre_comercial", "TEXT DEFAULT ''"),
            ("genero", "TEXT DEFAULT 'Unisex'"),
            ("capacidad_ml", "INTEGER DEFAULT 100"),
            ("botellas_100ml_cerradas", "INTEGER DEFAULT 0"),
            ("ml_disponibles_abiertos", "INTEGER DEFAULT 0"),
            ("decants_10ml_preparados", "INTEGER DEFAULT 0"),
            ("costo_usd", "REAL DEFAULT 0.0"),
            ("margen_100ml_custom", "REAL"),
            ("estado", "TEXT DEFAULT 'A pedido'"),
            ("notas_olfativas", "TEXT DEFAULT ''"),
            ("imagen_url", "TEXT DEFAULT ''"),
            ("destacado_portada", "BOOLEAN DEFAULT FALSE")
        ]

        for col_nombre, col_tipo in columnas_a_verificar:
            try:
                conn.execute(text(f'ALTER TABLE stock ADD COLUMN IF NOT EXISTS {col_nombre} {col_tipo}'))
            except Exception:
                pass

        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS historial (
                id SERIAL PRIMARY KEY,
                fecha TEXT,
                perfume TEXT,
                socio TEXT,
                tipo_movimiento TEXT,
                monto_ingreso_ars REAL DEFAULT 0.0,
                id_producto INTEGER DEFAULT 0,
                presentacion TEXT DEFAULT '',
                cantidad INTEGER DEFAULT 1
            )
        '''))

        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                cotizacion_dolar REAL,
                margen_100ml REAL,
                margen_decant REAL,
                costo_envase_decant_ars REAL,
                banner_portada_url TEXT DEFAULT '',
                gift_card_url TEXT DEFAULT ''
            )
        '''))
        
        try:
            conn.execute(text("ALTER TABLE config ADD COLUMN IF NOT EXISTS banner_portada_url TEXT DEFAULT ''"))
            conn.execute(text("ALTER TABLE config ADD COLUMN IF NOT EXISTS gift_card_url TEXT DEFAULT ''"))
        except Exception:
            pass

        conn.execute(text('''
            INSERT INTO config (id, cotizacion_dolar, margen_100ml, margen_decant, costo_envase_decant_ars, banner_portada_url, gift_card_url)
            VALUES (1, 1200.0, 30.0, 100.0, 800.0, :banner_def, '')
            ON CONFLICT (id) DO NOTHING
        '''), {"banner_def": BANNER_DEFAULT_BASE64})

        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS clientes_seguimiento (
                id SERIAL PRIMARY KEY,
                fecha_compra TEXT,
                cliente_nombre TEXT,
                cliente_celular TEXT,
                socio_vendedor TEXT,
                perfume TEXT,
                presentacion TEXT,
                dias_estimados INTEGER,
                fecha_recordatorio TEXT,
                estado TEXT DEFAULT 'Pendiente'
            )
        '''))

        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS egresos (
                id SERIAL PRIMARY KEY,
                fecha TEXT,
                categoria TEXT,
                descripcion TEXT,
                monto_ars REAL,
                socio_registra TEXT
            )
        '''))

        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS ordenes_compra (
                id SERIAL PRIMARY KEY,
                fecha TEXT,
                nombre TEXT,
                capacidad_ml INTEGER,
                cantidad INTEGER,
                costo_usd REAL,
                estado_inventario TEXT,
                detalle_reserva TEXT,
                socio_agrega TEXT
            )
        '''))

init_db()

# ---------------------------------------------------------
# CARGA DE DATOS (CON CACHÉ PARA VELOCIDAD EN CELULAR)
# ---------------------------------------------------------
@st.cache_data(ttl=45, show_spinner=False)
def cargar_datos_stock():
    df = fetch_df("SELECT * FROM stock")
    if not df.empty:
        if "capacidad_ml" in df.columns:
            df["capacidad_ml"] = df["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
        if "genero" in df.columns:
            df["genero"] = df["genero"].fillna("Unisex").replace("", "Unisex")
        if "destacado_portada" in df.columns:
            df["destacado_portada"] = df["destacado_portada"].fillna(False).astype(bool)
        else:
            df["destacado_portada"] = False
        
        if "nombre_comercial" in df.columns:
            df["nombre_catalogo"] = df.apply(
                lambda r: r["nombre_comercial"] if pd.notnull(r["nombre_comercial"]) and str(r["nombre_comercial"]).strip() != "" else r["nombre"], axis=1
            )
        else:
            df["nombre_catalogo"] = df["nombre"]
    else:
        df = pd.DataFrame(columns=["id", "nombre", "nombre_comercial", "nombre_catalogo", "tipo", "genero", "capacidad_ml", "botellas_100ml_cerradas", "ml_disponibles_abiertos", "decants_10ml_preparados", "costo_usd", "estado", "destacado_portada"])
    return df

@st.cache_data(ttl=45, show_spinner=False)
def cargar_historial():
    df = fetch_df("SELECT * FROM historial ORDER BY id DESC")
    if not df.empty and "fecha" in df.columns:
        df["fecha_dt"] = pd.to_datetime(df["fecha"], errors='coerce')
    return df

@st.cache_data(ttl=45, show_spinner=False)
def cargar_egresos():
    df = fetch_df("SELECT * FROM egresos ORDER BY id DESC")
    if not df.empty and "fecha" in df.columns:
        df["fecha_dt"] = pd.to_datetime(df["fecha"], errors='coerce')
    return df

@st.cache_data(ttl=45, show_spinner=False)
def cargar_seguimiento():
    return fetch_df("SELECT * FROM clientes_seguimiento ORDER BY fecha_recordatorio ASC")

@st.cache_data(ttl=45, show_spinner=False)
def cargar_ordenes_compra():
    df = fetch_df("SELECT * FROM ordenes_compra ORDER BY id ASC")
    if not df.empty and "capacidad_ml" in df.columns:
        df["capacidad_ml"] = df["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
    return df

@st.cache_data(ttl=60, show_spinner=False)
def cargar_config():
    df = fetch_df("SELECT cotizacion_dolar, margen_100ml, margen_decant, costo_envase_decant_ars, banner_portada_url, gift_card_url FROM config WHERE id = 1")
    if not df.empty:
        r = df.iloc[0]
        banner_url = str(r.get("banner_portada_url", "")) if pd.notnull(r.get("banner_portada_url")) else ""
        if banner_url.strip() == "":
            banner_url = BANNER_DEFAULT_BASE64
        gc_url = str(r.get("gift_card_url", "")) if pd.notnull(r.get("gift_card_url")) else ""
        return float(r["cotizacion_dolar"]), float(r["margen_100ml"]), float(r["margen_decant"]), float(r["costo_envase_decant_ars"]), banner_url, gc_url
    return 1200.0, 30.0, 100.0, 800.0, BANNER_DEFAULT_BASE64, ""

def guardar_config(dolar, m100, mdec, envase, banner_url="", gift_card_url=""):
    execute_query('''
        UPDATE config 
        SET cotizacion_dolar = :dolar, margen_100ml = :m100, margen_decant = :mdec, 
            costo_envase_decant_ars = :envase, banner_portada_url = :banner, gift_card_url = :gcard
        WHERE id = 1
    ''', {"dolar": dolar, "m100": m100, "mdec": mdec, "envase": envase, "banner": banner_url, "gcard": gift_card_url})

def obtener_fuente_gift_card(gc_db_url):
    if gc_db_url and str(gc_db_url).strip() != "":
        return str(gc_db_url).strip()
    if os.path.exists(RUTA_GIFT_CARD_LOCAL):
        return RUTA_GIFT_CARD_LOCAL
    return ""

def normalizar_texto(texto):
    if not texto:
        return ""
    txt = str(texto).lower().strip()
    txt = re.sub(r'\s+', ' ', txt)
    return txt

def extraer_perfume_y_precio(linea):
    linea = str(linea).encode('utf-8', 'ignore').decode('utf-8')
    cap_match = re.search(r'(\d+)\s*(?:ml|ML)\b', linea)
    cap_ml = int(cap_match.group(1)) if cap_match else 100

    linea_limpia = re.sub(r'(?i)\b\d+\s*(ml|gr|oz|un|unid|unidades|edp|edt|parfum)\b', '', linea)
    linea_limpia = re.sub(r'\(\d+\)', '', linea_limpia)
    
    match_precio = re.search(r'\$\s*(\d+[\.\,]?\d*)', linea_limpia)
    if match_precio:
        precio_str = match_precio.group(1)
        idx_precio = linea_limpia.find(match_precio.group(0))
        nombre = linea_limpia[:idx_precio].strip()
        try:
            precio = float(precio_str.replace(",", "."))
            return nombre, precio, cap_ml
        except ValueError:
            return None, None, 100
    else:
        numeros = re.findall(r'\b\d+[\.\,]?\d*\b', linea_limpia)
        if numeros:
            precio_str = numeros[-1]
            idx_num = linea_limpia.rfind(precio_str)
            nombre = linea_limpia[:idx_num].strip()
            nombre = re.sub(r'\s+\d+$', '', nombre)
            try:
                precio = float(precio_str.replace(",", "."))
                return nombre, precio, cap_ml
            except ValueError:
                return None, None, 100
    return None, None, 100

# ---------------------------------------------------------
# GENERACIÓN DE PDFS
# ---------------------------------------------------------
def generar_pdf_catalogo(df_cat):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    styles = getSampleStyleSheet()
    
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=colors.HexColor("#222222"))
    cell_bold = ParagraphStyle('CellBold', parent=styles['Normal'], fontSize=8, leading=10, textColor=colors.HexColor("#222222"), fontName="Helvetica-Bold")
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=COLOR_GOLD_PDF, fontName="Helvetica-Bold", alignment=1)

    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=22, leading=26, textColor=COLOR_BG_PDF, alignment=1)
    subtitle_style = ParagraphStyle('SubTitleStyle', parent=styles['Normal'], fontSize=11, leading=14, textColor=colors.HexColor("#777777"), alignment=1)
    
    story.append(Paragraph("STORIA PARFUMS", title_style))
    story.append(Paragraph("CADA FRAGANCIA CUENTA UNA HISTORIA", subtitle_style))
    story.append(Spacer(1, 15))
    
    headers = ["Perfume / Marca", "Género", "Presentación", "Disponibilidad", "Frasco Cerrado", "Decant 10 ml"]
    data = [[Paragraph(h, header_style) for h in headers]]
    
    for _, row in df_cat.iterrows():
        cap = limpiar_int_ml(row.get("capacidad_ml", 100), 100)
        gen = row.get("genero", "Unisex")
        tipo_str = f" ({row['tipo']})" if row.get("tipo") else ""
        nombre_vis = row.get("nombre_catalogo", row["nombre"])
        
        data.append([
            Paragraph(f"{nombre_vis}{tipo_str}", cell_bold),
            Paragraph(gen, cell_style),
            Paragraph(f"{cap} ml", cell_style),
            Paragraph(row["estado"], cell_style),
            Paragraph(fmt_ars(row['precio_100ml']), cell_style),
            Paragraph(fmt_ars(row['precio_decant']), cell_style)
        ])
        
    t = Table(data, colWidths=[170, 55, 65, 80, 90, 90])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t)
    doc.build(story)
    buffer.seek(0)
    return buffer

def generar_pdf_presupuesto(cliente, celular, socio_vendedor, items, subtotal, descuento, total):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=35, leftMargin=35, topMargin=35, bottomMargin=35)
    story = []
    styles = getSampleStyleSheet()
    
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=8.5, leading=11, textColor=colors.HexColor("#222222"))
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], fontSize=8.5, leading=11, textColor=COLOR_GOLD_PDF, fontName="Helvetica-Bold", alignment=1)

    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=22, leading=26, textColor=COLOR_BG_PDF)
    meta_style = ParagraphStyle('MetaStyle', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor("#555555"))
    
    story.append(Paragraph("STORIA PARFUMS", title_style))
    story.append(Paragraph("CADA FRAGANCIA CUENTA UNA HISTORIA", ParagraphStyle('Sub', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor("#777777"))))
    story.append(Spacer(1, 5))
    story.append(Paragraph(f"<b>Presupuesto para:</b> {cliente}", meta_style))
    if celular:
        story.append(Paragraph(f"<b>Celular:</b> {celular}", meta_style))
    story.append(Paragraph(f"<b>Atendido por:</b> {socio_vendedor}", meta_style))
    story.append(Paragraph(f"<b>Fecha:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style))
    story.append(Spacer(1, 15))
    
    headers = ["Producto", "Presentación", "Cant.", "Precio Unitario", "Subtotal"]
    data = [[Paragraph(h, header_style) for h in headers]]
    
    for item in items:
        data.append([
            Paragraph(item["nombre"], cell_style),
            Paragraph(item["presentacion"], cell_style),
            Paragraph(str(item["cantidad"]), cell_style),
            Paragraph(fmt_ars(item['precio_unitario']), cell_style),
            Paragraph(fmt_ars(item['subtotal']), cell_style)
        ])
        
    t = Table(data, colWidths=[220, 90, 40, 100, 90])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t)
    story.append(Spacer(1, 15))
    
    totales_data = [
        [Paragraph("Subtotal:", cell_style), Paragraph(fmt_ars(subtotal), cell_style)],
        [Paragraph("Descuento Aplicado:", cell_style), Paragraph(f"-{fmt_ars(descuento)}", cell_style)],
        [Paragraph("<b>TOTAL FINAL:</b>", cell_style), Paragraph(f"<b>{fmt_ars(total)}</b>", cell_style)]
    ]
    t_tot = Table(totales_data, colWidths=[380, 160])
    t_tot.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('PADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_tot)
    
    doc.build(story)
    buffer.seek(0)
    return buffer

def generar_pdf_reporte_contable(socio_filtro, periodo_str, df_ingresos, df_egresos, tot_ing, tot_eg, gan_neta):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    styles = getSampleStyleSheet()
    
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=colors.HexColor("#222222"))
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=COLOR_GOLD_PDF, fontName="Helvetica-Bold", alignment=1)
    
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=20, leading=24, textColor=COLOR_BG_PDF)
    meta_style = ParagraphStyle('MetaStyle', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor("#555555"))

    story.append(Paragraph("STORIA PARFUMS - REPORTE CONTABLE", title_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<b>Socio Vendedor:</b> {socio_filtro}", meta_style))
    story.append(Paragraph(f"<b>Período Consultado:</b> {periodo_str}", meta_style))
    story.append(Paragraph(f"<b>Fecha de Emisión:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style))
    story.append(Spacer(1, 12))

    resumen_data = [
        [Paragraph("🟢 Total Ingresos", header_style), Paragraph("🔴 Total Gastos/Egresos", header_style), Paragraph("🏆 Ganancia Neta", header_style)],
        [Paragraph(fmt_ars(tot_ing), cell_style), Paragraph(fmt_ars(tot_eg), cell_style), Paragraph(fmt_ars(gan_neta), cell_style)]
    ]
    t_res = Table(resumen_data, colWidths=[180, 180, 192])
    t_res.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_res)
    story.append(Spacer(1, 15))

    story.append(Paragraph("<b>Detalle de Ingresos (Ventas)</b>", meta_style))
    story.append(Spacer(1, 4))
    
    headers_ing = ["Fecha", "Perfume / Detalle", "Socio", "Tipo Movimiento", "Monto"]
    data_ing = [[Paragraph(h, header_style) for h in headers_ing]]
    
    if not df_ingresos.empty:
        for _, r in df_ingresos.iterrows():
            data_ing.append([
                Paragraph(str(r.get('fecha', '')), cell_style),
                Paragraph(str(r.get('perfume', '')), cell_style),
                Paragraph(str(r.get('socio', '')), cell_style),
                Paragraph(str(r.get('tipo_movimiento', '')), cell_style),
                Paragraph(fmt_ars(r.get('monto_ingreso_ars', 0)), cell_style)
            ])
    else:
        data_ing.append([Paragraph("Sin datos", cell_style)] * 5)

    t_ing = Table(data_ing, colWidths=[90, 160, 90, 112, 100])
    t_ing.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_ing)
    story.append(Spacer(1, 15))

    story.append(Paragraph("<b>Detalle de Gastos y Egresos</b>", meta_style))
    story.append(Spacer(1, 4))
    
    headers_eg = ["Fecha", "Categoría", "Descripción", "Registrado Por", "Monto"]
    data_eg = [[Paragraph(h, header_style) for h in headers_eg]]
    
    if not df_egresos.empty:
        for _, r in df_egresos.iterrows():
            data_eg.append([
                Paragraph(str(r.get('fecha', '')), cell_style),
                Paragraph(str(r.get('categoria', '')), cell_style),
                Paragraph(str(r.get('descripcion', '')), cell_style),
                Paragraph(str(r.get('socio_registra', '')), cell_style),
                Paragraph(fmt_ars(r.get('monto_ars', 0)), cell_style)
            ])
    else:
        data_eg.append([Paragraph("Sin datos", cell_style)] * 5)

    t_eg = Table(data_eg, colWidths=[90, 110, 152, 100, 100])
    t_eg.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_eg)

    doc.build(story)
    buffer.seek(0)
    return buffer

def generar_pdf_historial_ventas(df_hist_pdf, socio_filtro):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    styles = getSampleStyleSheet()
    
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=colors.HexColor("#222222"))
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], fontSize=8, leading=10, textColor=COLOR_GOLD_PDF, fontName="Helvetica-Bold", alignment=1)
    
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=20, leading=24, textColor=COLOR_BG_PDF)
    meta_style = ParagraphStyle('MetaStyle', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor("#555555"))

    story.append(Paragraph("STORIA PARFUMS - HISTORIAL DE VENTAS", title_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<b>Filtro Socio:</b> {socio_filtro}", meta_style))
    story.append(Paragraph(f"<b>Fecha de Emisión:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style))
    story.append(Spacer(1, 12))

    headers = ["Fecha", "Perfume", "Presentación", "Cant.", "Socio", "Detalle / Operación", "Monto"]
    data = [[Paragraph(h, header_style) for h in headers]]
    
    tot_monto = 0.0
    if not df_hist_pdf.empty:
        for _, r in df_hist_pdf.iterrows():
            m_val = float(r.get('monto_ingreso_ars', 0.0))
            tot_monto += m_val
            data.append([
                Paragraph(str(r.get('fecha', '')), cell_style),
                Paragraph(str(r.get('perfume', '')), cell_style),
                Paragraph(str(r.get('presentacion', '')), cell_style),
                Paragraph(str(r.get('cantidad', 1)), cell_style),
                Paragraph(str(r.get('socio', '')), cell_style),
                Paragraph(str(r.get('tipo_movimiento', '')), cell_style),
                Paragraph(fmt_ars(m_val), cell_style)
            ])
            
    t = Table(data, colWidths=[80, 110, 80, 32, 80, 90, 80])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 10))
    
    story.append(Paragraph(f"<b>Total Acumulado en este reporte:</b> {fmt_ars(tot_monto)}", meta_style))

    doc.build(story)
    buffer.seek(0)
    return buffer

def generar_pdf_orden_compra(socio_emite, df_items, total_usd, total_ars, dolar_prov):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=35, leftMargin=35, topMargin=35, bottomMargin=35)
    story = []
    styles = getSampleStyleSheet()
    
    cell_style = ParagraphStyle('CellStyle', parent=styles['Normal'], fontSize=8.5, leading=11, textColor=colors.HexColor("#222222"))
    header_style = ParagraphStyle('HeaderStyle', parent=styles['Normal'], fontSize=8.5, leading=11, textColor=COLOR_GOLD_PDF, fontName="Helvetica-Bold", alignment=1)

    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=20, leading=24, textColor=COLOR_BG_PDF)
    meta_style = ParagraphStyle('MetaStyle', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor("#555555"))
    
    story.append(Paragraph("STORIA PARFUMS - ORDEN DE COMPRA", title_style))
    story.append(Spacer(1, 5))
    story.append(Paragraph(f"<b>Solicitado por Socio:</b> {socio_emite}", meta_style))
    story.append(Paragraph(f"<b>Fecha de Solicitud:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}", meta_style))
    story.append(Paragraph(f"<b>Cotización Dólar Proveedor Aplicada:</b> {fmt_ars(dolar_prov)}", meta_style))
    story.append(Spacer(1, 15))
    
    headers = ["Perfume / Producto", "Vol (ml)", "Estado / Prioridad", "Cant.", "Costo USD", "Subtotal USD"]
    data = [[Paragraph(h, header_style) for h in headers]]
    
    for _, row in df_items.iterrows():
        est_txt = str(row['estado_inventario'])

        data.append([
            Paragraph(row["nombre"], cell_style),
            Paragraph(f"{limpiar_int_ml(row['capacidad_ml'], 100)} ml", cell_style),
            Paragraph(est_txt, cell_style),
            Paragraph(str(row["cantidad"]), cell_style),
            Paragraph(f"${row['costo_usd']:.2f}", cell_style),
            Paragraph(f"${row['subtotal_usd']:.2f}", cell_style)
        ])
        
    t = Table(data, colWidths=[190, 50, 110, 40, 70, 80])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), COLOR_BG_PDF),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t)
    story.append(Spacer(1, 15))
    
    totales_data = [
        [Paragraph("Total Estimado USD:", cell_style), Paragraph(f"${total_usd:.2f} USD", cell_style)],
        [Paragraph("Total Estimado ARS (Dólar Prov.):", cell_style), Paragraph(fmt_ars(total_ars), cell_style)]
    ]
    t_tot = Table(totales_data, colWidths=[380, 160])
    t_tot.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('PADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_tot)
    
    doc.build(story)
    buffer.seek(0)
    return buffer

# ---------------------------------------------------------
# INTERFAZ Y CONTROL DE SESIÓN
# ---------------------------------------------------------
if "socio_autenticado" not in st.session_state:
    st.session_state.socio_autenticado = None

if "carrito_cliente" not in st.session_state:
    st.session_state.carrito_cliente = []

if "limite_catalogo_cli" not in st.session_state:
    st.session_state.limite_catalogo_cli = 15

st.markdown("<h1 style='text-align: center; margin-bottom: 0px; font-weight: 300; letter-spacing: 6px; color: #6E2332;'>🎄 S T O R I A 🎅</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #A67C1E; letter-spacing: 4px; font-size: 0.75rem; text-transform: uppercase;'>P A R F U M S • EDICIÓN ESPECIAL FIESTAS</p>", unsafe_allow_html=True)
st.markdown("""
    <div class="holiday-garland" aria-hidden="true">
        <span class="bulb bulb-gold"></span>
        <span class="bulb bulb-burgundy"></span>
        <span class="bulb bulb-warm"></span>
        <span class="bulb bulb-gold"></span>
        <span class="bulb bulb-burgundy"></span>
        <span class="bulb bulb-warm"></span>
        <span class="bulb bulb-gold"></span>
        <span class="bulb bulb-burgundy"></span>
        <span class="bulb bulb-warm"></span>
        <span class="bulb bulb-gold"></span>
        <span class="bulb bulb-burgundy"></span>
        <span class="bulb bulb-warm"></span>
        <span class="bulb bulb-gold"></span>
    </div>
""", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #6E2332; font-style: italic; font-size: 0.85rem; margin-top: -6px; letter-spacing: 1px;'>✦ Cada fragancia cuenta una historia • Envíos sin cargo en Guaymallén, Godoy Cruz y Luján de Cuyo ✦</p>", unsafe_allow_html=True)
st.markdown("---")

dolar_hoy, margen_100_gen, margen_dec_gen, costo_envase, banner_portada_url, gift_card_url = cargar_config()
fuente_gift_card = obtener_fuente_gift_card(gift_card_url)

modo_acceso = st.sidebar.radio(
    "Acceso al Sistema:",
    ["📖 Catálogo Clientes (Libre)", "🔐 Panel Administrador (Socios)"]
)

# ---------------------------------------------------------
# MODO 1: CATÁLOGO PÚBLICO CLIENTE
# ---------------------------------------------------------
if modo_acceso == "📖 Catálogo Clientes (Libre)":
    
    with st.sidebar:
        st.markdown("---")
        st.markdown("### 🎄 Tu Carrito")
        
        if st.session_state.carrito_cliente:
            total_monto_carrito = sum(i['precio'] * i['cantidad'] for i in st.session_state.carrito_cliente)
            
            for idx_c, item_c in enumerate(st.session_state.carrito_cliente):
                subtot_item = item_c['precio'] * item_c['cantidad']
                st.markdown(f"""
                <div style="background-color: #FFFFFF; padding: 10px; border-radius: 8px; margin-bottom: 8px; border: 1px solid #DFC99B;">
                    <b>{item_c['nombre']}</b><br>
                    <small>{item_c['presentacion']} (x{item_c['cantidad']})</small><br>
                    <span style="color: #6E2332; font-weight: 600;">{fmt_ars(subtot_item)}</span>
                </div>
                """, unsafe_allow_html=True)
                
                if st.button("❌ Quitar", key=f"btn_quitar_cart_{idx_c}"):
                    st.session_state.carrito_cliente.pop(idx_c)
                    st.rerun()

            st.markdown(f"**Total Carrito: {fmt_ars(total_monto_carrito)}**")
            st.markdown("---")
            st.markdown("💬 **Enviar Pedido por WhatsApp:**")

            mensaje_whatsapp_partes = [f"- {i['nombre']} ({i['presentacion']}) x{i['cantidad']} : {fmt_ars(i['precio'] * i['cantidad'])}" for i in st.session_state.carrito_cliente]
            detalles_pedido_str = "Hola! Armé mi pedido en el escaparate digital de STORIA PARFUMS:\n" + "\n".join(mensaje_whatsapp_partes) + f"\n\n*TOTAL APROXIMADO: {fmt_ars(total_monto_carrito)}*\n¿Me confirman disponibilidad y seña?"
            msg_encoded_cart = urllib.parse.quote(detalles_pedido_str)

            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Tomás Cubillos"]}?text={msg_encoded_cart}" target="_blank" class="btn-whatsapp">💬 Tomás ({SOCIOS_ZONAS["Tomás Cubillos"]})</a>', unsafe_allow_html=True)
            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Sebastián Agüero"]}?text={msg_encoded_cart}" target="_blank" class="btn-whatsapp">💬 Sebastián ({SOCIOS_ZONAS["Sebastián Agüero"]})</a>', unsafe_allow_html=True)
            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Franco Navarrete"]}?text={msg_encoded_cart}" target="_blank" class="btn-whatsapp">💬 Franco ({SOCIOS_ZONAS["Franco Navarrete"]})</a>', unsafe_allow_html=True)

            if st.button("🗑️ Vaciar Carrito"):
                st.session_state.carrito_cliente = []
                st.rerun()
        else:
            st.info("Tu carrito está vacío. Explora el escaparate.")

    total_cant_items = sum(i['cantidad'] for i in st.session_state.carrito_cliente)
    if total_cant_items > 0:
        total_monto_carrito = sum(i['precio'] * i['cantidad'] for i in st.session_state.carrito_cliente)
        
        st.markdown(f"""
            <div class="cart-indicator-box">
                <div>
                    <span style="font-size: 1.05rem; font-weight: 500; color: #FFFFFF !important;">🎄 Tienes {total_cant_items} fragancia(s) seleccionada(s) ({fmt_ars(total_monto_carrito)})</span><br>
                    <small style="color: #FBF6EC !important;">Abre el menú lateral izquierdo para ver el detalle y realizar tu pedido vía WhatsApp.</small>
                </div>
            </div>
        """, unsafe_allow_html=True)

    if banner_portada_url and banner_portada_url.strip() != "":
        try:
            if banner_portada_url.startswith("data:image"):
                header, encoded = banner_portada_url.split(",", 1)
                img_bytes = base64.b64decode(encoded)
                st.image(img_bytes, use_container_width=True)
            else:
                st.image(banner_portada_url, use_container_width=True)
        except Exception:
            pass

    # ---------------------------------------------------------
    # SECCIÓN GIFT CARD STORIA PARFUMS
    # ---------------------------------------------------------
    with st.expander("🎁 Regalá una Gift Card STORIA PARFUMS", expanded=True):
        col_gc1, col_gc2 = st.columns([1.2, 1])
        with col_gc1:
            st.markdown('<div class="giftcard-img-wrap">', unsafe_allow_html=True)
            if fuente_gift_card:
                renderizar_imagen_producto(fuente_gift_card)
            else:
                st.markdown("""
                    <div class="giftcard-box" style="text-align:center;">
                        <h3 style="margin-bottom:4px;">✦ STORIA PARFUMS ✦</h3>
                        <h2 style="margin-top:0;">GIFT CARD</h2>
                        <p style="font-style:italic;">¡Que disfrutes tu regalo, te quiero mucho!</p>
                        <small>Subí <code>gift_card_storia.jpg</code> o cargala desde Panel Administrador → 🎁 Gift Card.</small>
                    </div>
                """, unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

        with col_gc2:
            st.markdown("""
                <div class="giftcard-box">
                    <div class="perfume-title">🎁 Regalá una experiencia olfativa</div>
                    <p style="font-size:0.9rem; color:#5A463A; margin-bottom:10px;">
                        Elegí el monto que quieras regalar o regalá un perfume/decant específico. La entregamos personalizada lista para dedicar.
                    </p>
                </div>
            """, unsafe_allow_html=True)
            gc_de_parte = st.text_input("De parte de:", placeholder="Tu nombre", key="gc_de_parte")
            gc_vale_por = st.text_input("Vale por (monto o fragancia):", placeholder="Ej. $50.000 ARS o 1 Frasco Khamrah", key="gc_vale_por")
            
            detalle_gc = gc_vale_por.strip() if gc_vale_por.strip() else "Monto a definir"
            remitente_gc = f" de parte de *{gc_de_parte.strip()}*" if gc_de_parte.strip() else ""
            msg_gc = (
                f"Hola! Quiero encargar una *Gift Card de STORIA PARFUMS*{remitente_gc}.\n"
                f"• *Vale por:* {detalle_gc}\n"
                f"¿Cómo coordinamos el pago y la entrega?"
            )
            msg_gc_enc = urllib.parse.quote(msg_gc)
            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Tomás Cubillos"]}?text={msg_gc_enc}" target="_blank" class="btn-whatsapp">🎁 Pedir Gift Card a Tomás ({SOCIOS_ZONAS["Tomás Cubillos"]})</a>', unsafe_allow_html=True)
            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Sebastián Agüero"]}?text={msg_gc_enc}" target="_blank" class="btn-whatsapp">🎁 Pedir Gift Card a Sebastián ({SOCIOS_ZONAS["Sebastián Agüero"]})</a>', unsafe_allow_html=True)
            st.markdown(f'<a href="https://wa.me/{SOCIOS_WHATSAPP["Franco Navarrete"]}?text={msg_gc_enc}" target="_blank" class="btn-whatsapp">🎁 Pedir Gift Card a Franco ({SOCIOS_ZONAS["Franco Navarrete"]})</a>', unsafe_allow_html=True)

    st.markdown("---")

    df_cat_base_gen = cargar_datos_stock()
    if not df_cat_base_gen.empty:
        df_cat_base_gen["estado"] = df_cat_base_gen["estado"].replace("Disponible en Proveedor", "A pedido").fillna("En Stock")
        
        df_cat_base_gen["costo_usd"] = pd.to_numeric(df_cat_base_gen["costo_usd"], errors='coerce').fillna(0.0)
        df_cat_base_gen["capacidad_ml"] = df_cat_base_gen["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
        df_cat_base_gen["decants_10ml_preparados"] = pd.to_numeric(df_cat_base_gen["decants_10ml_preparados"], errors='coerce').fillna(0).astype(int)
        df_cat_base_gen["botellas_100ml_cerradas"] = pd.to_numeric(df_cat_base_gen["botellas_100ml_cerradas"], errors='coerce').fillna(0).astype(int)
        df_cat_base_gen["ml_disponibles_abiertos"] = pd.to_numeric(df_cat_base_gen["ml_disponibles_abiertos"], errors='coerce').fillna(0).astype(int)

        tiene_existencias = (
            (df_cat_base_gen["botellas_100ml_cerradas"] > 0) |
            (df_cat_base_gen["decants_10ml_preparados"] > 0) |
            (df_cat_base_gen["ml_disponibles_abiertos"] >= 10)
        )
        df_cat_base_gen = df_cat_base_gen[
            (df_cat_base_gen["estado"].astype(str).str.strip() == "En Stock") | tiene_existencias
        ].copy()

        df_cat_base_gen["margen_100ml_custom"] = pd.to_numeric(df_cat_base_gen["margen_100ml_custom"], errors='coerce')
        df_cat_base_gen["margen_aplicado"] = df_cat_base_gen["margen_100ml_custom"].fillna(margen_100_gen)
        
        df_cat_base_gen["costo_ars"] = df_cat_base_gen["costo_usd"] * dolar_hoy
        df_cat_base_gen["precio_100ml_raw"] = df_cat_base_gen["costo_ars"] * (1 + (df_cat_base_gen["margen_aplicado"] / 100))
        df_cat_base_gen["precio_100ml"] = df_cat_base_gen["precio_100ml_raw"].apply(lambda x: redondear_monto(x, 100))
        
        df_cat_base_gen["costo_liquido_10ml"] = df_cat_base_gen.apply(
            lambda r: (r["costo_ars"] / r["capacidad_ml"] * 10) if r["capacidad_ml"] > 0 else (r["costo_ars"] * 0.10), axis=1
        )
        df_cat_base_gen["precio_decant_raw"] = (df_cat_base_gen["costo_liquido_10ml"] + costo_envase) * (1 + (margen_dec_gen / 100))
        df_cat_base_gen["precio_decant"] = df_cat_base_gen["precio_decant_raw"].apply(lambda x: redondear_monto(x, 100))

        col_f1, col_f2, col_f3, col_f4 = st.columns(4)
        with col_f1:
            busq_cli = st.text_input("🔍 Buscar fragancia...", placeholder="Ej. Khamrah, Club de Nuit...")
        with col_f2:
            filtro_genero = st.selectbox("👤 Género:", ["Todos los géneros", "Hombre", "Mujer", "Unisex"])
        with col_f3:
            marcas_disponibles = ["Todas las marcas"] + sorted(list(set(df_cat_base_gen["tipo"].dropna().unique())))
            filtro_marca = st.selectbox("🏷️ Marca / Casa:", marcas_disponibles)
        with col_f4:
            orden_filtro_cli = st.selectbox("🔀 Ordenar:", ["Recién Ingresados", "Precio: Menor a Mayor", "Precio: Mayor a Menor"], key="orden_filtro_cli")

        if busq_cli:
            df_cat_base_gen = df_cat_base_gen[df_cat_base_gen["nombre_catalogo"].astype(str).str.contains(busq_cli, case=False, na=False)]
        if filtro_genero != "Todos los géneros":
            df_cat_base_gen = df_cat_base_gen[df_cat_base_gen["genero"] == filtro_genero]
        if filtro_marca != "Todas las marcas":
            df_cat_base_gen = df_cat_base_gen[df_cat_base_gen["tipo"] == filtro_marca]

        if orden_filtro_cli == "Precio: Menor a Mayor":
            df_cat_base_gen = df_cat_base_gen.sort_values(by="precio_100ml", ascending=True).reset_index(drop=True)
        elif orden_filtro_cli == "Precio: Mayor a Menor":
            df_cat_base_gen = df_cat_base_gen.sort_values(by="precio_100ml", ascending=False).reset_index(drop=True)
        else:
            df_cat_base_gen = df_cat_base_gen.sort_values(by="id", ascending=False).reset_index(drop=True)

        total_resultados = len(df_cat_base_gen)
        df_mostrar_cli = df_cat_base_gen if busq_cli else df_cat_base_gen.head(st.session_state.limite_catalogo_cli)

        st.markdown("<br>", unsafe_allow_html=True)

        for _, r in df_mostrar_cli.iterrows():
            notas_html = f'<div class="perfume-notes">✦ {r["notas_olfativas"]}</div>' if pd.notnull(r.get("notas_olfativas")) and str(r.get("notas_olfativas")).strip() != "" else ""
            tipo_html = f' • <span style="color:#A67C1E;">{r["tipo"]}</span>' if pd.notnull(r.get("tipo")) and str(r.get("tipo")).strip() != "" else ""

            gen_val = r.get("genero", "Unisex")
            icon_gen = "♂️" if gen_val == "Hombre" else ("♀️" if gen_val == "Mujer" else "🚻")
            genero_badge = f'<span class="perfume-badge badge-genero">{icon_gen} {gen_val}</span>'

            txt_sen = f"🎄 {r['estado']}"
            nombre_vis = r["nombre_catalogo"]
            cap_ml = limpiar_int_ml(r.get("capacidad_ml", 100), 100)

            p_100ml_val = r['precio_100ml']
            p_decant_val = r['precio_decant']
            p_100ml_str = fmt_ars(p_100ml_val)
            p_decant_str = fmt_ars(p_decant_val)
            cnt_decants = r.get("decants_10ml_preparados", 0)
            cnt_ml_ab = r.get("ml_disponibles_abiertos", 0)

            stock_dec_html = '<span class="stock-badge-green"> (Disponible)</span>' if (cnt_decants > 0 or cnt_ml_ab >= 10) else '<span class="stock-badge-red"> (A pedido)</span>'

            precios_card_html = f"""
            <div style="margin-top: 10px;">
                <div>Frasco {cap_ml}ml: <span class="perfume-price">{p_100ml_str}</span></div>
                <div>Decant 10ml: <span class="perfume-price">{p_decant_str}</span>{stock_dec_html}</div>
            </div>
            """

            col_card_1, col_card_2 = st.columns([1, 3])
            with col_card_1:
                if not renderizar_imagen_producto(r.get("imagen_url")):
                    st.markdown("<h2 style='text-align: center; color: #C59B27;'>🎄</h2>", unsafe_allow_html=True)
            with col_card_2:
                card_html = f'<div class="perfume-card"><div class="perfume-title">✦ {nombre_vis}</div><span class="perfume-badge">{txt_sen}</span>{genero_badge}{tipo_html}{notas_html}{precios_card_html}</div>'
                st.markdown(card_html, unsafe_allow_html=True)

                col_btn_c1, col_btn_c2 = st.columns(2)
                with col_btn_c1:
                    if st.button(f"Añadir Frasco {cap_ml}ml", key=f"add_frasco_{r['id']}"):
                        st.session_state.carrito_cliente.append({
                            "nombre": nombre_vis,
                            "presentacion": f"Frasco Cerrado ({cap_ml}ml)",
                            "cantidad": 1,
                            "precio": p_100ml_val
                        })
                        st.success(f"¡{nombre_vis} ({cap_ml}ml) agregado!")
                        st.rerun()
                with col_btn_c2:
                    if st.button(f"Añadir Decant 10ml", key=f"add_decant_{r['id']}"):
                        st.session_state.carrito_cliente.append({
                            "nombre": nombre_vis,
                            "presentacion": "Decant 10ml",
                            "cantidad": 1,
                            "precio": p_decant_val
                        })
                        st.success(f"¡{nombre_vis} (Decant 10ml) agregado!")
                        st.rerun()

        if not busq_cli and total_resultados > st.session_state.limite_catalogo_cli:
            st.caption(f"Mostrando {len(df_mostrar_cli)} de {total_resultados} fragancias.")
            if st.button("✨ Ver más fragancias"):
                st.session_state.limite_catalogo_cli += 15
                st.rerun()

# ---------------------------------------------------------
# MODO 2: PANEL DE ADMINISTRADOR
# ---------------------------------------------------------
else:
    st.sidebar.markdown("---")
    
    if st.session_state.socio_autenticado is None:
        st.header("🔐 Ingreso de Socios")
        
        with st.form("login_form"):
            socio_ingresado = st.selectbox("Selecciona Socio / Usuario:", SOCIOS)
            clave_ingresada = st.text_input("Ingresa tu Contraseña:", type="password")
            btn_login = st.form_submit_button("Ingresar")
            
            if btn_login:
                if clave_ingresada == USUARIOS_SOCIOS.get(socio_ingresado):
                    st.session_state.socio_autenticado = socio_ingresado
                    st.success(f"Bienvenido {socio_ingresado}")
                    st.rerun()
                else:
                    st.error("❌ Contraseña incorrecta.")
    
    else:
        st.sidebar.success(f"👤 Socio: **{st.session_state.socio_autenticado}**")
        if st.sidebar.button("🚪 Cerrar Sesión"):
            st.session_state.socio_autenticado = None
            st.rerun()

        st.sidebar.markdown("---")
        seccion_admin = st.sidebar.radio(
            "Gestión Interna:",
            [
                "📦 Stock & Precios", 
                "🖼️ Banner de Portada",
                "🎁 Gift Card",
                "✨ Destacados Portada",
                "📋 Crear Presupuesto",
                "🛒 Registrar Venta", 
                "💬 Seguimiento & Clientes",
                "📊 Contabilidad & Gastos",
                "📦 Orden de Compra Proveedor",
                "➕ Agregar Perfume", 
                "📄 Cargar PDF Proveedor",
                "✏️ Editar / Eliminar",
                "📜 Historial",
                "💾 Copias de Seguridad"
            ]
        )

        st.sidebar.caption(f"💵 Dólar Sistema: **{fmt_ars(dolar_hoy)}**")

        # --- SECCIÓN: STOCK & PRECIOS ---
        if seccion_admin == "📦 Stock & Precios":
            st.header("📦 Inventario Global")
            
            col_p1, col_p2 = st.columns(2)
            with col_p1:
                st.metric("Cotización Dólar Sistema", fmt_ars(dolar_hoy))
            with col_p2:
                st.metric("Envase Decant", fmt_ars(costo_envase))

            df = cargar_datos_stock()

            if not df.empty:
                df["costo_usd"] = pd.to_numeric(df["costo_usd"], errors='coerce').fillna(0.0)
                df["capacidad_ml"] = df["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
                df["genero"] = df["genero"].fillna("Unisex").replace("", "Unisex")
                df["estado"] = df["estado"].replace("Disponible en Proveedor", "A pedido").fillna("A pedido")
                
                df["margen_100ml_custom"] = pd.to_numeric(df["margen_100ml_custom"], errors='coerce')
                df["margen_aplicado"] = df["margen_100ml_custom"].fillna(margen_100_gen)
                
                df["costo_100ml_ars"] = df["costo_usd"] * dolar_hoy
                df["precio_venta_100ml_raw"] = df["costo_100ml_ars"] * (1 + (df["margen_aplicado"] / 100))
                df["precio_venta_100ml_ars"] = df["precio_venta_100ml_raw"].apply(lambda x: redondear_monto(x, 100))
                
                df["costo_liquido_10ml"] = df.apply(
                    lambda r: (r["costo_100ml_ars"] / r["capacidad_ml"] * 10) if r["capacidad_ml"] > 0 else (r["costo_100ml_ars"] * 0.10), axis=1
                )
                df["precio_venta_decant_raw"] = (df["costo_liquido_10ml"] + costo_envase) * (1 + (margen_dec_gen / 100))
                df["precio_venta_decant_10ml_ars"] = df["precio_venta_decant_raw"].apply(lambda x: redondear_monto(x, 100))

                col_s1, col_s2, col_s3, col_s4 = st.columns(4)
                with col_s1:
                    busqueda = st.text_input("🔍 Buscar perfume:", placeholder="Ej. Khamrah, Club de Nuit...")
                with col_s2:
                    filtro_gen_adm = st.selectbox("👤 Género:", ["Todos", "Hombre", "Mujer", "Unisex"])
                with col_s3:
                    filtro_estado = st.multiselect("Estado:", df["estado"].unique())
                with col_s4:
                    marcas_adm = ["Todas"] + sorted(list(set(df["tipo"].dropna().unique())))
                    filtro_marca_adm = st.selectbox("🏷️ Marca:", marcas_adm)

                orden_filtro = st.selectbox(
                    "🔀 Filtrar y Ordenar Lista:",
                    [
                        "Predeterminado (Destacados y Stock primero)",
                        "Solo en Stock",
                        "Precio: Menor a Mayor",
                        "Precio: Mayor a Menor",
                        "Recién Ingresados"
                    ]
                )

                if busqueda:
                    df = df[df["nombre_catalogo"].astype(str).str.contains(busqueda, case=False, na=False)]
                if filtro_gen_adm != "Todos":
                    df = df[df["genero"] == filtro_gen_adm]
                if filtro_estado:
                    df = df[df["estado"].isin(filtro_estado)]
                if filtro_marca_adm != "Todas":
                    df = df[df["tipo"] == filtro_marca_adm]

                if orden_filtro == "Solo en Stock":
                    df = df[df["estado"] == "En Stock"]
                    df = df.sort_values(by="id", ascending=False).reset_index(drop=True)
                elif orden_filtro == "Precio: Menor a Mayor":
                    df = df.sort_values(by="precio_venta_100ml_ars", ascending=True).reset_index(drop=True)
                elif orden_filtro == "Precio: Mayor a Menor":
                    df = df.sort_values(by="precio_venta_100ml_ars", ascending=False).reset_index(drop=True)
                elif orden_filtro == "Recién Ingresados":
                    df = df.sort_values(by="id", ascending=False).reset_index(drop=True)
                else:
                    df["orden_portada_val"] = df["destacado_portada"].apply(lambda x: 0 if x == True else 1)
                    df["orden_stock_val"] = df["estado"].apply(lambda x: 0 if x == 'En Stock' else 1)
                    df = df.sort_values(by=["orden_portada_val", "orden_stock_val", "id"], ascending=[True, True, False]).reset_index(drop=True)

                modo_vista = st.radio("Modo de Vista:", ["📱 Tarjetas (Ideal Celular)", "📊 Tabla Completa"], horizontal=True)

                if modo_vista == "📱 Tarjetas (Ideal Celular)":
                    for _, r in df.iterrows():
                        notas_str = f"<div><b>Notas:</b> {r['notas_olfativas']}</div>" if pd.notnull(r.get("notas_olfativas")) and str(r.get("notas_olfativas")).strip() != "" else ""
                        tipo_str = f" ({r['tipo']})" if pd.notnull(r.get("tipo")) and str(r.get("tipo")).strip() != "" else ""
                        gen_str = f" • <span style='color:#6E2332;'>[{r['genero']}]</span>"
                        dest_badge_str = " ✦ <b>[Destacado Portada]</b>" if r.get("destacado_portada") else ""
                        p_100_card = fmt_ars(r['precio_venta_100ml_ars'])
                        p_dec_card = fmt_ars(r['precio_venta_decant_10ml_ars'])
                        cap = limpiar_int_ml(r.get("capacidad_ml", 100), 100)
                        nombre_vis = r["nombre_catalogo"]

                        card_admin_html = f'<div class="perfume-card"><div class="perfume-title">{nombre_vis}</div><span class="perfume-badge">{r["estado"]}</span>{dest_badge_str}{tipo_str}{gen_str}{notas_str}<div style="margin-top: 8px;"><div><b>Frasco ({cap}ml):</b> <span class="perfume-price">{p_100_card}</span> <small>({r["botellas_100ml_cerradas"]} un)</small></div><div><b>Decants 10ml Listos:</b> <span class="perfume-price">{p_dec_card}</span> <small>({r["decants_10ml_preparados"]} un en stock)</small></div><div style="font-size: 0.8rem; color: #7A5C47; margin-top: 4px;">Costo USD: ${r["costo_usd"]:.2f}</div></div></div>'
                        st.markdown(card_admin_html, unsafe_allow_html=True)
                else:
                    df_display = df.copy()
                    df_display["precio_100ml_formatted"] = df_display["precio_venta_100ml_ars"].apply(fmt_ars)
                    df_display["precio_10ml_formatted"] = df_display["precio_venta_decant_10ml_ars"].apply(fmt_ars)
                    
                    df_display = df_display.rename(columns={
                        "id": "ID", "nombre_catalogo": "Perfume", "genero": "Género", "tipo": "Marca / Categoría", "capacidad_ml": "Vol (ml)", "estado": "Estado",
                        "botellas_100ml_cerradas": "Frascos", "decants_10ml_preparados": "Decants Stock", "costo_usd": "USD",
                        "destacado_portada": "Destacado", "precio_100ml_formatted": "Precio Frasco", "precio_10ml_formatted": "Precio 10ml"
                    })
                    st.dataframe(df_display[["ID", "Perfume", "Género", "Marca / Categoría", "Vol (ml)", "Estado", "Destacado", "Frascos", "Decants Stock", "Precio Frasco", "Precio 10ml"]], use_container_width=True)
            else:
                st.info("No hay perfumes registrados.")

        # --- SECCIÓN: BANNER DE PORTADA ---
        elif seccion_admin == "🖼️ Banner de Portada":
            st.header("🖼️ Imagen Fija de Portada (Banner)")
            st.info("💡 Sube una imagen desde tu dispositivo para fijarla como banner principal en la portada del catálogo.")

            with st.form("form_banner_portada"):
                banner_file = st.file_uploader("Subir imagen para el Banner (JPG/PNG)", type=["jpg", "jpeg", "png"])
                url_banner_input = st.text_input("O pega una URL pública de imagen:", value="", placeholder="https://...")
                
                btn_save_banner = st.form_submit_button("💾 Guardar Banner")

                if btn_save_banner:
                    final_url = banner_portada_url
                    if banner_file is not None:
                        bytes_img = banner_file.read()
                        mime_t = banner_file.type if banner_file.type else "image/jpeg"
                        final_url = f"data:{mime_t};base64," + base64.b64encode(bytes_img).decode('utf-8')
                    elif url_banner_input.strip() != "":
                        final_url = url_banner_input.strip()

                    guardar_config(dolar_hoy, margen_100_gen, margen_dec_gen, costo_envase, final_url, gift_card_url)
                    st.success("¡Banner de portada actualizado con éxito!")
                    st.rerun()

            if st.button("🗑️ Quitar Banner Actual"):
                guardar_config(dolar_hoy, margen_100_gen, margen_dec_gen, costo_envase, "", gift_card_url)
                st.success("Banner removido.")
                st.rerun()

            if banner_portada_url and banner_portada_url.strip() != "":
                st.markdown("---")
                st.subheader("👁️ Vista Previa Actual:")
                renderizar_imagen_producto(banner_portada_url)

        # --- SECCIÓN: GIFT CARD ---
        elif seccion_admin == "🎁 Gift Card":
            st.header("🎁 Imagen de Gift Card en Catálogo")
            st.info("💡 Subí el diseño de la Gift Card desde tu teléfono o computadora para mostrarlo en la sección de regalos del catálogo.")

            with st.form("form_gift_card_admin"):
                gc_file = st.file_uploader("Subir imagen de Gift Card (JPG/PNG)", type=["jpg", "jpeg", "png"])
                url_gc_input = st.text_input("O pega una URL pública de imagen:", value="", placeholder="https://...")
                btn_save_gc = st.form_submit_button("💾 Guardar Gift Card")

                if btn_save_gc:
                    final_gc = gift_card_url
                    if gc_file is not None:
                        bytes_gc = gc_file.read()
                        mime_gc = gc_file.type if gc_file.type else "image/jpeg"
                        final_gc = f"data:{mime_gc};base64," + base64.b64encode(bytes_gc).decode('utf-8')
                    elif url_gc_input.strip() != "":
                        final_gc = url_gc_input.strip()

                    guardar_config(dolar_hoy, margen_100_gen, margen_dec_gen, costo_envase, banner_portada_url, final_gc)
                    st.success("¡Imagen de Gift Card actualizada con éxito!")
                    st.rerun()

            if st.button("🔄 Volver al archivo local (gift_card_storia.jpg)"):
                guardar_config(dolar_hoy, margen_100_gen, margen_dec_gen, costo_envase, banner_portada_url, "")
                st.success("Se usará el archivo local gift_card_storia.jpg si está en la carpeta del proyecto.")
                st.rerun()

            if fuente_gift_card:
                st.markdown("---")
                st.subheader("👁️ Vista Previa Actual:")
                renderizar_imagen_producto(fuente_gift_card)

        # --- SECCIÓN: DESTACADOS PORTADA ---
        elif seccion_admin == "✨ Destacados Portada":
            st.header("✨ Configurar Destacados de Portada")
            st.info("💡 Selecciona qué fragancias deseas destacar (si no hay un banner de imagen fija activo).")

            df_dest_conf = cargar_datos_stock()

            if not df_dest_conf.empty:
                destacados_actuales = df_dest_conf[df_dest_conf["destacado_portada"] == True]["id"].tolist()
                
                st.subheader(f"Fragancias actualmente destacadas ({len(destacados_actuales)}):")
                if destacados_actuales:
                    for id_f in destacados_actuales:
                        row_f = df_dest_conf[df_dest_conf["id"] == id_f]
                        if not row_f.empty:
                            st.markdown(f"✦ **{row_f.iloc[0]['nombre_catalogo']}** ({row_f.iloc[0]['tipo']})")

                st.markdown("---")
                with st.form("form_destacados_portada"):
                    opciones_perf = df_dest_conf["nombre_catalogo"].tolist()
                    default_sel = df_dest_conf[df_dest_conf["destacado_portada"] == True]["nombre_catalogo"].tolist()
                    
                    seleccionados_portada = st.multiselect("Selecciona fragancias para la portada:", options=opciones_perf, default=default_sel)
                    btn_guardar_dest = st.form_submit_button("💾 Guardar Destacados de Portada")
                    
                    if btn_guardar_dest:
                        execute_query("UPDATE stock SET destacado_portada = FALSE")
                        if seleccionados_portada:
                            for nom_sel in seleccionados_portada:
                                execute_query("UPDATE stock SET destacado_portada = TRUE WHERE nombre_comercial = :nom OR nombre = :nom", {"nom": nom_sel})
                        st.success("¡Destacados de portada actualizados con éxito!")
                        st.rerun()
            else:
                st.info("No hay productos cargados en el inventario.")

        # --- SECCIÓN: PRESUPUESTOS ---
        elif seccion_admin == "📋 Crear Presupuesto":
            st.header("📋 Generar Presupuesto")
            
            col_pr1, col_pr2, col_pr3 = st.columns(3)
            with col_pr1:
                nombre_cliente = st.text_input("Nombre del Cliente / Contacto:", value="Cliente")
            with col_pr2:
                celular_cliente = st.text_input("Celular del Cliente (Ej: 2611234567):", placeholder="Ej: 2611234567")
            with col_pr3:
                socio_presupuesto = st.selectbox("👤 Socio Vendedor (Obligatorio):", options=SOCIOS, index=SOCIOS.index(st.session_state.socio_autenticado))

            df_p = cargar_datos_stock()
            
            if not df_p.empty:
                df_p["costo_usd"] = pd.to_numeric(df_p["costo_usd"], errors='coerce').fillna(0.0)
                df_p["capacidad_ml"] = df_p["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
                df_p["margen_100ml_custom"] = pd.to_numeric(df_p["margen_100ml_custom"], errors='coerce')
                df_p["margen"] = df_p["margen_100ml_custom"].fillna(margen_100_gen)
                
                df_p["precio_100ml_raw"] = (df_p["costo_usd"] * dolar_hoy) * (1 + (df_p["margen"] / 100))
                df_p["precio_100ml"] = df_p["precio_100ml_raw"].apply(lambda x: redondear_monto(x, 100))
                
                df_p["costo_liquido_10ml"] = df_p.apply(
                    lambda r: ((r["costo_usd"] * dolar_hoy) / r["capacidad_ml"] * 10) if r["capacidad_ml"] > 0 else (r["costo_usd"] * dolar_hoy * 0.10), axis=1
                )
                df_p["precio_decant_raw"] = (df_p["costo_liquido_10ml"] + costo_envase) * (1 + (margen_dec_gen / 100))
                df_p["precio_decant"] = df_p["precio_decant_raw"].apply(lambda x: redondear_monto(x, 100))

                if "items_presupuesto" not in st.session_state:
                    st.session_state.items_presupuesto = []
                    
                p_sel = st.selectbox("Perfume:", df_p["nombre_catalogo"].tolist())
                p_data_temp = df_p[df_p["nombre_catalogo"] == p_sel].iloc[0]
                cap_temp = limpiar_int_ml(p_data_temp.get("capacidad_ml", 100), 100)

                with st.form("form_item_presupuesto"):
                    col_pitem1, col_pitem2 = st.columns([2, 1])
                    with col_pitem1:
                        pres_sel = st.selectbox("Presentación:", [f"Frasco Cerrado ({cap_temp}ml)", "Decant 10ml"])
                    with col_pitem2:
                        cant_sel = st.number_input("Cantidad:", min_value=1, value=1, step=1)
                        desc_individual = st.number_input("Descuento Individual ($ ARS):", min_value=0.0, value=0.0, step=500.0)
                        
                    add_item = st.form_submit_button("➕ Agregar a la Lista")
                    
                    if add_item:
                        p_unit_base = p_data_temp["precio_100ml"] if "Frasco" in pres_sel else p_data_temp["precio_decant"]
                        p_unit_final = redondear_monto(max(0.0, p_unit_base - desc_individual), 100)
                        st.session_state.items_presupuesto.append({
                            "nombre": p_sel, "presentacion": pres_sel,
                            "cantidad": cant_sel, "precio_unitario": p_unit_final, "subtotal": p_unit_final * cant_sel
                        })
                        st.success(f"Agregado {p_sel}")
                        st.rerun()
                        
                if st.session_state.items_presupuesto:
                    st.subheader("🛒 Items en el Presupuesto")
                    
                    for idx_p, item_p in enumerate(st.session_state.items_presupuesto):
                        col_pi1, col_pi2, col_pi3, col_pi4, col_pi5 = st.columns([3, 2, 1, 2, 1])
                        with col_pi1:
                            st.write(f"**{item_p['nombre']}**")
                        with col_pi2:
                            st.write(f"{item_p['presentacion']}")
                        with col_pi3:
                            st.write(f"x{item_p['cantidad']}")
                        with col_pi4:
                            st.write(f"{fmt_ars(item_p['subtotal'])}")
                        with col_pi5:
                            if st.button("🗑️", key=f"btn_del_p_item_{idx_p}"):
                                st.session_state.items_presupuesto.pop(idx_p)
                                st.rerun()

                    subtotal_pres = sum(i["subtotal"] for i in st.session_state.items_presupuesto)

                    st.markdown("---")
                    st.subheader("🎁 Descuento General sobre la Compra")
                    
                    tipo_descuento = st.radio("Tipo de Descuento General:", ["Sin Descuento Extra", "Monto Fijo Manual ($ ARS)", "Descuento en Lista (%)", "Porcentaje Personalizado (%)"], horizontal=True)
                    monto_desc_pres = 0.0
                    
                    if tipo_descuento == "Descuento en Lista (%)":
                        pct_desc = st.selectbox("Selecciona Porcentaje:", [0, 5, 10, 15, 20], index=0)
                        monto_desc_pres = subtotal_pres * (pct_desc / 100.0)
                    elif tipo_descuento == "Monto Fijo Manual ($ ARS)":
                        monto_manual = st.number_input("Ingresa monto en Pesos ($ ARS):", min_value=0.0, max_value=float(subtotal_pres), value=0.0, step=500.0)
                        monto_desc_pres = float(monto_manual)
                    elif tipo_descuento == "Porcentaje Personalizado (%)":
                        pct_manual = st.number_input("Ingresa porcentaje exacto (%):", min_value=0.0, max_value=100.0, value=0.0, step=0.5)
                        monto_desc_pres = subtotal_pres * (pct_manual / 100.0)

                    total_pres = redondear_monto(max(0.0, subtotal_pres - monto_desc_pres), 100)
                    
                    col_tot1, col_tot2, col_tot3 = st.columns(3)
                    with col_tot1:
                        st.metric("Subtotal", fmt_ars(subtotal_pres))
                    with col_tot2:
                        st.metric("Descuento", f"-{fmt_ars(monto_desc_pres)}")
                    with col_tot3:
                        st.metric("TOTAL FINAL", fmt_ars(total_pres))
                    
                    pdf_pres_bytes = generar_pdf_presupuesto(nombre_cliente, celular_cliente, socio_presupuesto, st.session_state.items_presupuesto, subtotal_pres, monto_desc_pres, total_pres)
                    
                    col_btn1, col_btn2 = st.columns(2)
                    with col_btn1:
                        st.download_button(
                            label="📄 Descargar Presupuesto PDF",
                            data=pdf_pres_bytes,
                            file_name=f"Presupuesto_{nombre_cliente}_{socio_presupuesto}.pdf",
                            mime="application/pdf"
                        )
                    with col_btn2:
                        chk_limpiar_p = st.checkbox("⚠️ ¿Confirmar limpieza de lista?", key="chk_clear_presupuesto")
                        if st.button("🗑️ Limpiar Lista Completa"):
                            if chk_limpiar_p:
                                st.session_state.items_presupuesto = []
                                st.rerun()
                            else:
                                st.warning("Marca la casilla para limpiar la lista.")

        # --- SECCIÓN: REGISTRAR VENTA ---
        elif seccion_admin == "🛒 Registrar Venta":
            st.header("🛒 Registrar Venta Multi-Item")
            
            col_vcli1, col_vcli2, col_vcli3 = st.columns(3)
            with col_vcli1:
                cliente_venta = st.text_input("Nombre del Cliente:", value="Cliente")
            with col_vcli2:
                celular_venta = st.text_input("Número de Celular del Cliente (Ej: 2611234567):", placeholder="Ej: 2611234567")
            with col_vcli3:
                socio_vendedor_real = st.selectbox("👤 Socio Vendedor:", options=SOCIOS, index=SOCIOS.index(st.session_state.socio_autenticado))

            df_actual = cargar_datos_stock()

            if not df_actual.empty:
                df_actual["costo_usd"] = pd.to_numeric(df_actual["costo_usd"], errors='coerce').fillna(0.0)
                df_actual["capacidad_ml"] = df_actual["capacidad_ml"].apply(lambda v: limpiar_int_ml(v, 100))
                df_actual["margen_100ml_custom"] = pd.to_numeric(df_actual["margen_100ml_custom"], errors='coerce')
                df_actual["margen"] = df_actual["margen_100ml_custom"].fillna(margen_100_gen)
                
                df_actual["precio_100ml_raw"] = (df_actual["costo_usd"] * dolar_hoy) * (1 + (df_actual["margen"] / 100))
                df_actual["precio_100ml"] = df_actual["precio_100ml_raw"].apply(lambda x: redondear_monto(x, 100))
                
                df_actual["costo_liquido_10ml"] = df_actual.apply(
                    lambda r: ((r["costo_usd"] * dolar_hoy) / r["capacidad_ml"] * 10) if r["capacidad_ml"] > 0 else (r["costo_usd"] * dolar_hoy * 0.10), axis=1
                )
                df_actual["precio_decant_raw"] = (df_actual["costo_liquido_10ml"] + costo_envase) * (1 + (margen_dec_gen / 100))
                df_actual["precio_decant"] = df_actual["precio_decant_raw"].apply(lambda x: redondear_monto(x, 100))

                if "items_venta" not in st.session_state:
                    st.session_state.items_venta = []

                p_sel_v = st.selectbox("Perfume a vender:", df_actual["nombre_catalogo"].tolist())
                p_data_v = df_actual[df_actual["nombre_catalogo"] == p_sel_v].iloc[0]
                cap_v = limpiar_int_ml(p_data_v.get("capacidad_ml", 100), 100)

                with st.form("form_item_venta"):
                    st.subheader("➕ Agregar Perfume / Decant a la Venta")
                    col_vi1, col_vi2 = st.columns([2, 1])
                    with col_vi1:
                        pres_sel_v = st.selectbox("Presentación:", [f"Frasco Cerrado ({cap_v}ml)", "Decant 10ml (Listo)", "Descontar 10ml de frasco abierto"])
                    with col_vi2:
                        cant_sel_v = st.number_input("Cantidad unidades:", min_value=1, value=1, step=1)
                        desc_ind_v = st.number_input("Descuento Individual ($ ARS):", min_value=0.0, value=0.0, step=500.0)
                        dias_estimados_uso = st.selectbox("⏱️ Tiempo estimado de uso:", [1, 30, 60, 90, 120, 180], index=3)
                        
                    add_vitem = st.form_submit_button("➕ Agregar a la Venta")

                    if add_vitem:
                        p_unit_base = p_data_v["precio_100ml"] if "Frasco" in pres_sel_v else p_data_v["precio_decant"]
                        p_unit_final = redondear_monto(max(0.0, p_unit_base - desc_ind_v), 100)
                        
                        st.session_state.items_venta.append({
                            "id_producto": int(p_data_v["id"]),
                            "nombre": p_sel_v,
                            "presentacion": pres_sel_v,
                            "cantidad": cant_sel_v,
                            "precio_unitario": p_unit_final,
                            "subtotal": p_unit_final * cant_sel_v,
                            "dias_estimados": dias_estimados_uso,
                            "capacidad_ml": cap_v,
                            "costo_usd": float(p_data_v.get("costo_usd", 0.0))
                        })
                        st.success(f"Agregado {p_sel_v}")
                        st.rerun()

                if st.session_state.items_venta:
                    st.markdown("---")
                    st.subheader("🛒 Resumen de la Venta a Confirmar")
                    
                    for idx_v, item_v in enumerate(st.session_state.items_venta):
                        col_vi_1, col_vi_2, col_vi_3, col_vi_4, col_vi_5 = st.columns([3, 2, 1, 2, 1])
                        with col_vi_1:
                            st.write(f"**{item_v['nombre']}**")
                        with col_vi_2:
                            st.write(f"{item_v['presentacion']}")
                        with col_vi_3:
                            st.write(f"x{item_v['cantidad']}")
                        with col_vi_4:
                            st.write(f"{fmt_ars(item_v['subtotal'])}")
                        with col_vi_5:
                            if st.button("🗑️", key=f"btn_del_v_item_{idx_v}"):
                                st.session_state.items_venta.pop(idx_v)
                                st.rerun()

                    subtotal_v = sum(i["subtotal"] for i in st.session_state.items_venta)

                    st.subheader("🎁 Descuento General sobre Total de Venta")
                    tipo_desc_v = st.radio("Tipo de Descuento General:", ["Sin Descuento Extra", "Monto Fijo en Pesos ($ ARS)", "Porcentaje Personalizado (%)"], horizontal=True)
                    
                    monto_desc_v = 0.0
                    if tipo_desc_v == "Monto Fijo en Pesos ($ ARS)":
                        monto_desc_v = float(st.number_input("Monto en Pesos ($ ARS):", min_value=0.0, max_value=float(subtotal_v), value=0.0, step=500.0))
                    elif tipo_desc_v == "Porcentaje Personalizado (%)":
                        pct_v = st.number_input("Porcentaje (%):", min_value=0.0, max_value=100.0, value=0.0, step=0.5)
                        monto_desc_v = subtotal_v * (pct_v / 100.0)

                    total_v = redondear_monto(max(0.0, subtotal_v - monto_desc_v), 100)

                    col_vtot1, col_vtot2, col_vtot3 = st.columns(3)
                    with col_vtot1:
                        st.metric("Subtotal Venta", fmt_ars(subtotal_v))
                    with col_vtot2:
                        st.metric("Descuento Total", f"-{fmt_ars(monto_desc_v)}")
                    with col_vtot3:
                        st.metric("TOTAL REAL A COBRAR", fmt_ars(total_v))

                    st.markdown("---")
                    col_vbtn1, col_vbtn2 = st.columns(2)
                    
                    with col_vbtn1:
                        if st.button("🚀 Confirmar Venta, Descontar Stock & Registrar Ingreso"):
                            fecha_actual = datetime.now()
                            fecha_actual_str = fecha_actual.strftime("%Y-%m-%d %H:%M:%S")
                            factor_descuento = (total_v / subtotal_v) if subtotal_v > 0 else 1.0

                            for item in st.session_state.items_venta:
                                id_p = item["id_producto"]
                                df_stock_p = fetch_df("SELECT botellas_100ml_cerradas, ml_disponibles_abiertos, decants_10ml_preparados, capacidad_ml FROM stock WHERE id = :id_p", {"id_p": id_p})
                                
                                if not df_stock_p.empty:
                                    r_p = df_stock_p.iloc[0]
                                    botellas = int(r_p["botellas_100ml_cerradas"])
                                    ml = int(r_p["ml_disponibles_abiertos"])
                                    decants = int(r_p["decants_10ml_preparados"])
                                    cap_tot = limpiar_int_ml(r_p["capacidad_ml"], 100)
                                    cant = item["cantidad"]
                                    pres = item["presentacion"]
                                    monto_cobrado_real_item = redondear_monto(item['subtotal'] * factor_descuento, 100)

                                    if "Frasco" in pres:
                                        nuevas_botellas = max(0, botellas - cant)
                                        nuevo_est = "En Stock" if (nuevas_botellas > 0 or decants > 0 or ml >= 10) else "A pedido"
                                        execute_query('''
                                            UPDATE stock 
                                            SET botellas_100ml_cerradas = :nbot, estado = :est, monto_senado_ars = 0, cliente_senado = '', socio_asignado = '' 
                                            WHERE id = :id_p
                                        ''', {"nbot": nuevas_botellas, "est": nuevo_est, "id_p": id_p})

                                    elif "Listo" in pres:
                                        nuevos_decants = max(0, decants - cant)
                                        nuevo_est = "En Stock" if (nuevos_decants > 0 or botellas > 0 or ml >= 10) else "A pedido"
                                        execute_query('''
                                            UPDATE stock 
                                            SET decants_10ml_preparados = :ndec, estado = :est, monto_senado_ars = 0, cliente_senado = '', socio_asignado = '' 
                                            WHERE id = :id_p
                                        ''', {"ndec": nuevos_decants, "est": nuevo_est, "id_p": id_p})

                                    elif "abierto" in pres:
                                        ml_necesarios = cant * 10
                                        if ml >= ml_necesarios:
                                            nuevos_ml = ml - ml_necesarios
                                            nuevo_est = "En Stock" if (nuevos_ml >= 10 or botellas > 0 or decants > 0) else "A pedido"
                                            execute_query("UPDATE stock SET ml_disponibles_abiertos = :nml, estado = :est, monto_senado_ars = 0, socio_asignado = '' WHERE id = :id_p", {"nml": nuevos_ml, "est": nuevo_est, "id_p": id_p})
                                        elif botellas > 0:
                                            nuevas_bot = botellas - 1
                                            nuevos_ml = ml + cap_tot - ml_necesarios
                                            nuevo_est = "En Stock" if (nuevas_bot > 0 or decants > 0 or nuevos_ml >= 10) else "A pedido"
                                            execute_query("UPDATE stock SET botellas_100ml_cerradas = :nbot, ml_disponibles_abiertos = :nml, estado = :est WHERE id = :id_p", {"nbot": nuevas_bot, "nml": nuevos_ml, "est": nuevo_est, "id_p": id_p})

                                    info_cli = f"Cliente: {cliente_venta}" + (f" (Cel: {celular_venta})" if celular_venta else "")
                                    execute_query('''
                                        INSERT INTO historial (fecha, perfume, socio, tipo_movimiento, monto_ingreso_ars, id_producto, presentacion, cantidad) 
                                        VALUES (:fec, :perf, :soc, :tip, :mon, :idp, :pres, :cant)
                                    ''', {"fec": fecha_actual_str, "perf": item['nombre'], "soc": socio_vendedor_real, "tip": f"{pres} (x{cant}) - {info_cli}", "mon": monto_cobrado_real_item, "idp": id_p, "pres": pres, "cant": cant})

                                    dias_u = item.get("dias_estimados", 90)
                                    fecha_rec = (fecha_actual + timedelta(days=dias_u)).strftime("%Y-%m-%d")
                                    execute_query('''
                                        INSERT INTO clientes_seguimiento (fecha_compra, cliente_nombre, cliente_celular, socio_vendedor, perfume, presentacion, dias_estimados, fecha_recordatorio, estado)
                                        VALUES (:fcomp, :cnom, :ccel, :svend, :perf, :pres, :dias, :frec, 'Pendiente')
                                    ''', {"fcomp": fecha_actual.strftime("%Y-%m-%d"), "cnom": cliente_venta, "ccel": celular_venta, "svend": socio_vendedor_real, "perf": item['nombre'], "pres": pres, "dias": dias_u, "frec": fecha_rec})

                            st.session_state.items_venta = []
                            st.success("¡Venta registrada con éxito!")
                            st.rerun()

                    with col_vbtn2:
                        chk_canc_v = st.checkbox("⚠️ ¿Confirmar cancelación?", key="chk_cancel_venta")
                        if st.button("🗑️ Cancelar / Limpiar Lista Completa"):
                            if chk_canc_v:
                                st.session_state.items_venta = []
                                st.rerun()
                            else:
                                st.warning("Marca la casilla para confirmar.")

        # --- SECCIÓN: SEGUIMIENTO & CLIENTES ---
        elif seccion_admin == "💬 Seguimiento & Clientes":
            st.header("💬 Seguimiento de Clientes & Recordatorios WhatsApp")
            st.info("💡 Este módulo calcula el tiempo estimado de uso del perfume. Cuando llega la fecha, permite enviar WhatsApp directo o eliminar el registro.")

            df_seg = cargar_seguimiento()

            if not df_seg.empty:
                hoy_str = datetime.now().strftime("%Y-%m-%d")
                df_seg["vencido"] = df_seg["fecha_recordatorio"] <= hoy_str
                df_vencidos = df_seg[df_seg["vencido"] & (df_seg["estado"] == "Pendiente")]
                df_proximos = df_seg[~df_seg["vencido"] & (df_seg["estado"] == "Pendiente")]
                df_contactados = df_seg[df_seg["estado"] == "Contactado"]

                st.subheader(f"🚨 Clientes para Contactar Hoy ({len(df_vencidos)})")
                if not df_vencidos.empty:
                    for _, row_c in df_vencidos.iterrows():
                        msg_auto = f"Hola {row_c['cliente_nombre']}! Te escribimos de STORIA PARFUMS. Esperamos que estés disfrutando tu perfume {row_c['perfume']} ✨. Calculamos que ya debe estar por terminarse o listo para renovar. Te dejamos nuestro catálogo actualizado: {URL_CATALOGO_PUBLICO}"
                        msg_enc = urllib.parse.quote(msg_auto)
                        cel_clean = formatear_celular_wa(row_c['cliente_celular'])
                        
                        col_seg1, col_seg2 = st.columns([3, 1])
                        with col_seg1:
                            st.markdown(f"""
                            <div style="background-color: #FDF3F2; border-left: 4px solid #6E2332; padding: 10px; border-radius: 6px; margin-bottom: 8px;">
                                <b>👤 Cliente:</b> {row_c['cliente_nombre']} (Cel: {row_c['cliente_celular']})<br>
                                <b>🌸 Perfume:</b> {row_c['perfume']} ({row_c['presentacion']})<br>
                                <b>📅 Fecha Compra:</b> {row_c['fecha_compra']} | <b>Vendedor:</b> {row_c['socio_vendedor']}
                            </div>
                            """, unsafe_allow_html=True)
                        with col_seg2:
                            if cel_clean:
                                st.markdown(f'<a href="https://wa.me/{cel_clean}?text={msg_enc}" target="_blank" class="btn-whatsapp">💬 Enviar WhatsApp</a>', unsafe_allow_html=True)
                            
                            if st.button("✅ Contactado", key=f"btn_mark_{row_c['id']}"):
                                execute_query("UPDATE clientes_seguimiento SET estado = 'Contactado' WHERE id = :id_seg", {"id_seg": row_c['id']})
                                st.rerun()

                            confirm_del_seg = st.checkbox("⚠️ ¿Confirmar eliminación?", key=f"chk_del_seg_{row_c['id']}")
                            if st.button("🗑️ Eliminar", key=f"btn_del_seg_{row_c['id']}"):
                                if confirm_del_seg:
                                    execute_query("DELETE FROM clientes_seguimiento WHERE id = :id_seg", {"id_seg": row_c['id']})
                                    st.success("Registro eliminado.")
                                    st.rerun()
                                else:
                                    st.warning("Marca la casilla para confirmar.")
                else:
                    st.success("🎉 ¡No hay recordatorios pendientes para contactar hoy!")

                st.markdown("---")
                st.subheader("📅 Próximos Vencimientos Estimados")
                if not df_proximos.empty:
                    for _, row_p in df_proximos.iterrows():
                        col_p1, col_p2 = st.columns([3, 1])
                        with col_p1:
                            st.markdown(f"**👤 {row_p['cliente_nombre']}** | {row_p['perfume']} ({row_p['presentacion']}) - Recordatorio: `{row_p['fecha_recordatorio']}`")
                        with col_p2:
                            confirm_del_prox = st.checkbox("⚠️ ¿Confirmar eliminación?", key=f"chk_del_prox_{row_p['id']}")
                            if st.button("🗑️ Eliminar", key=f"btn_del_prox_{row_p['id']}"):
                                if confirm_del_prox:
                                    execute_query("DELETE FROM clientes_seguimiento WHERE id = :id_seg", {"id_seg": row_p['id']})
                                    st.rerun()
                                else:
                                    st.warning("Marca la casilla para confirmar.")

                if not df_contactados.empty:
                    with st.expander("✅ Ver Historial de Clientes Contactados"):
                        st.dataframe(df_contactados[["fecha_compra", "cliente_nombre", "perfume", "socio_vendedor", "estado"]], use_container_width=True)
            else:
                st.info("Aún no hay registros de clientes en el sistema de seguimiento.")

        # --- SECCIÓN: CONTABILIDAD & GASTOS ---
        elif seccion_admin == "📊 Contabilidad & Gastos":
            st.header("📊 Contabilidad, Gastos y Balance de Caja")
            st.info("💡 Lleva el control contable completo con reportes temporales y filtros por socio.")

            with st.expander("➕ Registrar Nuevo Gasto / Egreso"):
                with st.form("form_egreso", clear_on_submit=True):
                    col_eg1, col_eg2 = st.columns(2)
                    with col_eg1:
                        cat_gasto = st.selectbox("Categoría del Gasto:", ["Envases / Decants", "Bolsas & Packings", "Tarjetas / Etiquetas", "Envíos / Logística", "Compra Stock", "Marketing / Publicidad", "Otros Gastos"])
                        desc_gasto = st.text_input("Descripción del Gasto:", placeholder="Ej. 100 bolsas kraft personalizadas")
                    with col_eg2:
                        monto_gasto = st.number_input("Monto en Pesos ($ ARS):", min_value=0.0, value=0.0, step=500.0)
                        socio_gasto = st.selectbox("Socio que abonó el gasto:", SOCIOS, index=SOCIOS.index(st.session_state.socio_autenticado))
                    
                    btn_save_eg = st.form_submit_button("💾 Registar Gasto")
                    if btn_save_eg and monto_gasto > 0:
                        f_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        execute_query("INSERT INTO egresos (fecha, categoria, descripcion, monto_ars, socio_registra) VALUES (:fec, :cat, :desc, :mon, :soc)",
                                      {"fec": f_hoy, "cat": cat_gasto, "desc": desc_gasto, "mon": monto_gasto, "soc": socio_gasto})
                        st.success("¡Gasto registrado con éxito!")
                        st.rerun()

            st.markdown("---")
            st.subheader("📅 Filtro de Fecha y Socio para Reportes Contables")

            col_cf1, col_cf2 = st.columns([2, 1])
            with col_cf1:
                tipo_filtro_f = st.radio("Selecciona Período a consultar:", ["Todo el Histórico", "Por Mes / Año", "Por Día Específico", "Rango de Fechas"], horizontal=True)
            with col_cf2:
                socio_filtro_contable = st.selectbox("👤 Filtrar Vendedor:", ["Todos los Socios"] + SOCIOS)

            df_hist_c = cargar_historial()
            df_eg_c = cargar_egresos()

            df_h_filt = df_hist_c.copy()
            df_e_filt = df_eg_c.copy()

            periodo_txt = "Todo el Histórico"

            if tipo_filtro_f == "Por Mes / Año":
                col_m1, col_m2 = st.columns(2)
                with col_m1:
                    mes_sel = st.selectbox("Mes:", list(range(1, 13)), index=datetime.now().month - 1)
                with col_m2:
                    anio_sel = st.number_input("Año:", min_value=2020, max_value=2030, value=datetime.now().year)

                periodo_txt = f"{mes_sel}/{anio_sel}"
                if not df_h_filt.empty and "fecha_dt" in df_h_filt.columns:
                    df_h_filt = df_h_filt[(df_h_filt["fecha_dt"].dt.month == mes_sel) & (df_h_filt["fecha_dt"].dt.year == anio_sel)]
                if not df_e_filt.empty and "fecha_dt" in df_e_filt.columns:
                    df_e_filt = df_e_filt[(df_e_filt["fecha_dt"].dt.month == mes_sel) & (df_e_filt["fecha_dt"].dt.year == anio_sel)]

            elif tipo_filtro_f == "Por Día Específico":
                dia_sel = st.date_input("Selecciona Día:", value=datetime.now().date())
                dia_str = dia_sel.strftime("%Y-%m-%d")
                periodo_txt = dia_str

                if not df_h_filt.empty and "fecha" in df_h_filt.columns:
                    df_h_filt = df_h_filt[df_h_filt["fecha"].astype(str).str.startswith(dia_str)]
                if not df_e_filt.empty and "fecha" in df_e_filt.columns:
                    df_e_filt = df_e_filt[df_e_filt["fecha"].astype(str).str.startswith(dia_str)]

            elif tipo_filtro_f == "Rango de Fechas":
                col_r1, col_r2 = st.columns(2)
                with col_r1:
                    f_inicio = st.date_input("Fecha Inicio:", value=datetime.now().date() - timedelta(days=30))
                with col_r2:
                    f_fin = st.date_input("Fecha Fin:", value=datetime.now().date())

                periodo_txt = f"{f_inicio.strftime('%d/%m/%Y')} al {f_fin.strftime('%d/%m/%Y')}"
                if not df_h_filt.empty and "fecha_dt" in df_h_filt.columns:
                    df_h_filt = df_h_filt[(df_h_filt["fecha_dt"].dt.date >= f_inicio) & (df_h_filt["fecha_dt"].dt.date <= f_fin)]
                if not df_e_filt.empty and "fecha_dt" in df_e_filt.columns:
                    df_e_filt = df_e_filt[(df_e_filt["fecha_dt"].dt.date >= f_inicio) & (df_e_filt["fecha_dt"].dt.date <= f_fin)]

            if socio_filtro_contable != "Todos los Socios":
                if not df_h_filt.empty and "socio" in df_h_filt.columns:
                    df_h_filt = df_h_filt[df_h_filt["socio"] == socio_filtro_contable]

            total_ingresos = df_h_filt["monto_ingreso_ars"].sum() if not df_h_filt.empty and "monto_ingreso_ars" in df_h_filt.columns else 0.0
            total_egresos = df_e_filt["monto_ars"].sum() if not df_e_filt.empty and "monto_ars" in df_e_filt.columns else 0.0
            ganancia_neta = total_ingresos - total_egresos
            cant_ventas = len(df_h_filt) if not df_h_filt.empty else 0

            st.markdown("---")
            col_m1, col_m2, col_m3, col_m4 = st.columns(4)
            with col_m1:
                st.metric("🟢 Ingresos (Ventas)", fmt_ars(total_ingresos))
            with col_m2:
                st.metric("🔴 Egresos (Gastos)", fmt_ars(total_egresos))
            with col_m3:
                st.metric("🏆 GANANCIA NETA", fmt_ars(ganancia_neta))
            with col_m4:
                st.metric("🛒 Cantidad Ventas", str(cant_ventas))

            st.markdown("---")
            pdf_contable_bytes = generar_pdf_reporte_contable(socio_filtro_contable, periodo_txt, df_h_filt, df_e_filt, total_ingresos, total_egresos, ganancia_neta)
            st.download_button(
                label="📄 Descargar Reporte Contable Completo (PDF)",
                data=pdf_contable_bytes,
                file_name=f"Reporte_Contable_Storia_{socio_filtro_contable.replace(' ', '_')}.pdf",
                mime="application/pdf"
            )

            st.markdown("---")
            col_tab1, col_tab2 = st.columns(2)
            with col_tab1:
                st.subheader("🔴 Egresos del Período")
                if not df_e_filt.empty:
                    st.dataframe(df_e_filt[["fecha", "categoria", "descripcion", "monto_ars", "socio_registra"]], use_container_width=True)
                else:
                    st.caption("Sin gastos en este período.")

            with col_tab2:
                st.subheader("🟢 Ventas del Período")
                if not df_h_filt.empty:
                    st.dataframe(df_h_filt[["fecha", "perfume", "tipo_movimiento", "socio", "monto_ingreso_ars"]], use_container_width=True)
                else:
                    st.caption("Sin ventas en este período.")

        # --- SECCIÓN: ORDEN DE COMPRA PROVEEDOR ---
        elif seccion_admin == "📦 Orden de Compra Proveedor":
            st.header("📦 Generar Orden de Compra para Proveedor")
            st.info("💡 Todos los ítems cargados aquí quedan guardados en la base de datos compartida entre socios.")

            dolar_proveedor = st.number_input(
                "💵 Cotización Dólar del Proveedor ($ ARS):",
                min_value=1.0,
                value=float(dolar_hoy),
                step=10.0,
                help="Esta cotización aplica solo para esta Orden de Compra."
            )

            df_st_oc = cargar_datos_stock()

            tab_oc1, tab_oc2 = st.tabs(["📌 Seleccionar de Stock / Inventario", "➕ Agregar Producto Nuevo (Fuera de Inventario)"])

            with tab_oc1:
                if not df_st_oc.empty:
                    p_oc_sel = st.selectbox("Seleccionar perfume del Inventario:", df_st_oc["nombre_catalogo"].tolist())
                    p_data_oc = df_st_oc[df_st_oc["nombre_catalogo"] == p_oc_sel].iloc[0]
                    cap_oc = limpiar_int_ml(p_data_oc.get("capacidad_ml", 100), 100)

                    with st.form("form_add_oc_stock", clear_on_submit=True):
                        col_oc1, col_oc2 = st.columns([2, 1])
                        with col_oc1:
                            est_inv = p_data_oc.get("estado", "En Stock")
                            st.caption(f"📌 **Estado Actual:** {est_inv}")
                        with col_oc2:
                            cant_oc = st.number_input("Cantidad a pedir:", min_value=1, value=1, step=1)
                            costo_override = st.number_input("Costo USD (Lista Proveedor):", min_value=0.0, value=float(p_data_oc["costo_usd"]), step=1.0)
                        
                        btn_oc_add = st.form_submit_button("➕ Agregar a la Orden de Compra")
                        if btn_oc_add:
                            f_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            execute_query('''
                                INSERT INTO ordenes_compra (fecha, nombre, capacidad_ml, cantidad, costo_usd, estado_inventario, detalle_reserva, socio_agrega)
                                VALUES (:fec, :nom, :cap, :cant, :costo, :est, '', :soc)
                            ''', {"fec": f_now, "nom": p_oc_sel, "cap": cap_oc, "cant": cant_oc, "costo": costo_override, "est": est_inv, "soc": st.session_state.socio_autenticado})
                            st.success(f"¡{p_oc_sel} agregado a la Orden de Compra!")
                            st.rerun()

            with tab_oc2:
                with st.form("form_add_oc_nuevo", clear_on_submit=True):
                    col_ocn1, col_ocn2 = st.columns(2)
                    with col_ocn1:
                        nom_nuevo_oc = st.text_input("Nombre del nuevo perfume:")
                        cap_nuevo_oc = st.number_input("Capacidad ML:", min_value=10, value=100, step=5)
                    with col_ocn2:
                        cant_nuevo_oc = st.number_input("Cantidad a pedir:", min_value=1, value=1, step=1)
                        costo_nuevo_oc = st.number_input("Costo USD unidad:", min_value=0.0, value=0.0, step=1.0)
                    
                    btn_oc_nuevo_add = st.form_submit_button("➕ Agregar Producto Nuevo")
                    if btn_oc_nuevo_add and nom_nuevo_oc.strip() != "":
                        f_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        execute_query('''
                            INSERT INTO ordenes_compra (fecha, nombre, capacidad_ml, cantidad, costo_usd, estado_inventario, detalle_reserva, socio_agrega)
                            VALUES (:fec, :nom, :cap, :cant, :costo, 'Nuevo', '', :soc)
                        ''', {"fec": f_now, "nom": nom_nuevo_oc.strip(), "cap": int(cap_nuevo_oc), "cant": cant_nuevo_oc, "costo": costo_nuevo_oc, "soc": st.session_state.socio_autenticado})
                        st.success(f"¡{nom_nuevo_oc.strip()} agregado a la Orden de Compra!")
                        st.rerun()

            df_oc_saved = cargar_ordenes_compra()

            if not df_oc_saved.empty:
                st.markdown("---")
                st.subheader("📝 Lista Compartida de Orden de Compra (Vista Interna)")

                df_oc_saved["subtotal_usd"] = df_oc_saved["costo_usd"] * df_oc_saved["cantidad"]
                df_oc_saved["costo_ars_prov"] = df_oc_saved["subtotal_usd"] * dolar_proveedor
                df_oc_saved["precio_sugerido_ars"] = df_oc_saved["costo_usd"].apply(
                    lambda c: redondear_monto((c * dolar_proveedor) * (1 + (margen_100_gen / 100)), 100)
                )

                for idx, row_oc in df_oc_saved.iterrows():
                    col_oc_i1, col_oc_i2 = st.columns([3, 1])
                    cap_ml_clean = limpiar_int_ml(row_oc['capacidad_ml'], 100)
                    with col_oc_i1:
                        est_badge = f"<b>[{row_oc['estado_inventario']}]</b>"
                        st.markdown(f"""
                        <div style="background-color: #FFFFFF; padding: 10px; border-radius: 6px; margin-bottom: 6px; border-left: 3px solid #6E2332; border: 1px solid #DFC99B;">
                            <b>{row_oc['nombre']}</b> ({cap_ml_clean}ml) x {row_oc['cantidad']} un | {est_badge}<br>
                            <small>Costo USD: <b>${row_oc['costo_usd']:.2f}</b> | Subtotal USD: <b>${row_oc['subtotal_usd']:.2f}</b> | Costo ARS Prov: <b>{fmt_ars(row_oc['costo_ars_prov'])}</b> | PVP Sugerido: <b>{fmt_ars(row_oc['precio_sugerido_ars'])}</b> | Creado por: {row_oc['socio_agrega']}</small>
                        </div>
                        """, unsafe_allow_html=True)
                    with col_oc_i2:
                        confirm_del_oc = st.checkbox("⚠️ ¿Confirmar eliminación?", key=f"chk_del_oc_{row_oc['id']}")
                        if st.button("🗑️ Eliminar", key=f"btn_del_oc_{row_oc['id']}"):
                            if confirm_del_oc:
                                execute_query("DELETE FROM ordenes_compra WHERE id = :id_oc", {"id_oc": row_oc['id']})
                                st.rerun()
                            else:
                                st.warning("Marca la casilla para confirmar.")

                tot_usd_oc = df_oc_saved["subtotal_usd"].sum()
                tot_ars_oc = tot_usd_oc * dolar_proveedor

                st.markdown("---")
                col_octot1, col_octot2 = st.columns(2)
                with col_octot1:
                    st.metric("Total Estimado USD", f"${tot_usd_oc:.2f} USD")
                with col_octot2:
                    st.metric("Total Estimado ARS (Dólar Prov.)", fmt_ars(tot_ars_oc))

                pdf_oc_bytes = generar_pdf_orden_compra(st.session_state.socio_autenticado, df_oc_saved, tot_usd_oc, tot_ars_oc, dolar_proveedor)

                col_ocbtn1, col_ocbtn2 = st.columns(2)
                with col_ocbtn1:
                    st.download_button(
                        label="📄 Descargar Orden de Compra para Proveedor (PDF)",
                        data=pdf_oc_bytes,
                        file_name=f"Orden_Compra_Storia_{datetime.now().strftime('%d_%m_%Y')}.pdf",
                        mime="application/pdf"
                    )
                with col_ocbtn2:
                    confirm_vaciar_oc = st.checkbox("⚠️ ¿Confirmar eliminación?", key="chk_vaciar_oc_all")
                    if st.button("🚨 Vaciar Orden de Compra Completa"):
                        if confirm_vaciar_oc:
                            execute_query("DELETE FROM ordenes_compra")
                            st.success("Orden de compra vaciada.")
                            st.rerun()
                        else:
                            st.warning("Marca la casilla para vaciar toda la orden.")
            else:
                st.info("No hay ítems agregados en la orden de compra actual.")

        # --- SECCIÓN: AGREGAR PERFUME ---
        elif seccion_admin == "➕ Agregar Perfume":
            st.header("➕ Cargar Producto Manual")
            with st.form("form_alta", clear_on_submit=True):
                nombre = st.text_input("Nombre del perfume")
                nombre_comercial = st.text_input("Nombre Comercial (Opcional - Visible en Catálogo):", placeholder="Ej: Nombre limpio")
                
                col_a1, col_a2, col_a3 = st.columns(3)
                with col_a1:
                    tipo = st.selectbox("Marca / Categoría", CATEGORIAS, index=0)
                with col_a2:
                    genero_sel = st.selectbox("Género", GENEROS, index=0)
                with col_a3:
                    capacidad_ml = st.number_input("Capacidad Total en ML", min_value=10, value=100, step=5)

                estado = st.selectbox("Estado inicial", ESTADOS)
                costo_usd = st.number_input("Costo USD ($)", min_value=0.0, value=0.0, step=1.0)
                
                col_st1, col_st2, col_st3 = st.columns(3)
                with col_st1:
                    botellas = st.number_input("Frascos Cerrados en Stock", min_value=0, value=1 if estado == "En Stock" else 0)
                with col_st2:
                    ml_abiertos = st.number_input("ml Abiertos en Frasco", min_value=0, max_value=int(capacidad_ml), value=0)
                with col_st3:
                    decants = st.number_input("Cantidad Decants 10ml Listos", min_value=0, value=0)
                
                st.markdown("---")
                
                notas_olfativas = st.text_input("Notas Olfativas (Opcional):", placeholder="Ej. Bergamota, Vainilla, Ámbar")
                imagen_url = st.text_input("URL Imagen (Opcional):", placeholder="https://ejemplo.com/foto.jpg")
                destacado_portada_new = st.checkbox("✦ Destacar en Portada (Escaparate Principal)")
                
                if st.form_submit_button("Guardar Perfume"):
                    if nombre.strip() != "":
                        df_ex = fetch_df("SELECT id, nombre FROM stock")
                        nom_norm = normalizar_texto(nombre.strip())
                        encontrado_id = None
                        if not df_ex.empty:
                            for _, r in df_ex.iterrows():
                                if normalizar_texto(r["nombre"]) == nom_norm:
                                    encontrado_id = r["id"]
                                    break

                        if encontrado_id:
                            execute_query('''
                                UPDATE stock 
                                SET tipo = :tipo, genero = :genero, capacidad_ml = :cap, botellas_100ml_cerradas = :bot, ml_disponibles_abiertos = :mlab, 
                                    decants_10ml_preparados = :dec, costo_usd = :costo, estado = :est,
                                    notas_olfativas = :notas, imagen_url = :img, nombre_comercial = :nom_com, destacado_portada = :dest
                                WHERE id = :idp
                            ''', {"tipo": tipo, "genero": genero_sel, "cap": int(capacidad_ml), "bot": botellas, "mlab": ml_abiertos, "dec": decants, "costo": costo_usd, "est": estado, "notas": notas_olfativas, "img": imagen_url, "nom_com": nombre_comercial.strip(), "dest": destacado_portada_new, "idp": encontrado_id})
                            st.warning("Producto actualizado sin duplicar.")
                        else:
                            execute_query('''
                                INSERT INTO stock (nombre, nombre_comercial, tipo, genero, capacidad_ml, botellas_100ml_cerradas, ml_disponibles_abiertos, decants_10ml_preparados, costo_usd, estado, notas_olfativas, imagen_url, destacado_portada)
                                VALUES (:nom, :nom_com, :tipo, :genero, :cap, :bot, :mlab, :dec, :costo, :est, :notas, :img, :dest)
                            ''', {"nom": nombre.strip(), "nom_com": nombre_comercial.strip(), "tipo": tipo, "genero": genero_sel, "cap": int(capacidad_ml), "bot": botellas, "mlab": ml_abiertos, "dec": decants, "costo": costo_usd, "est": estado, "notas": notas_olfativas, "img": imagen_url, "dest": destacado_portada_new})
                            st.success("¡Perfume guardado!")
                            
                        st.rerun()

        # --- SECCIÓN: CARGAR PDF PROVEEDOR ---
        elif seccion_admin == "📄 Cargar PDF Proveedor":
            st.header("📄 Procesar PDF Proveedor")
            st.info("💡 Sube tu PDF de proveedor para actualizar precios y referencias automáticamente.")
            
            with st.expander("⚙️ Ajustes de Precios Globales"):
                nuevo_dolar = st.number_input("Dólar Sistema (ARS)", value=float(dolar_hoy))
                nuevo_m100 = st.number_input("Margen Frasco %", value=float(margen_100_gen))
                nuevo_mdec = st.number_input("Margen Decant %", value=float(margen_dec_gen))
                nuevo_envase = st.number_input("Envase Decant (ARS)", value=float(costo_envase))
                if st.button("Guardar Configuración"):
                    guardar_config(nuevo_dolar, nuevo_m100, nuevo_mdec, nuevo_envase, banner_portada_url, gift_card_url)
                    st.success("Configuración actualizada.")
                    st.rerun()

            uploaded_pdf = st.file_uploader("Subir PDF de Proveedor", type=["pdf"])

            if uploaded_pdf is not None:
                try:
                    reader = pypdf.PdfReader(uploaded_pdf)
                    texto_completo = ""
                    for page in reader.pages:
                        txt_p = page.extract_text()
                        if txt_p:
                            texto_completo += txt_p + "\n"

                    items = []
                    for l in texto_completo.split("\n"):
                        p_nom, p_cost, p_cap = extraer_perfume_y_precio(l)
                        if p_nom and p_cost and len(p_nom) > 2 and p_cost > 3:
                            items.append({"nombre": str(p_nom), "costo_usd": float(p_cost), "capacidad_ml": int(p_cap)})

                    if items:
                        df_pdf = pd.DataFrame(items)
                        df_pdf["nombre_norm"] = df_pdf["nombre"].apply(normalizar_texto)
                        df_pdf = df_pdf.drop_duplicates(subset=["nombre_norm"]).drop(columns=["nombre_norm"])
                        st.write(f"Detectados: **{len(df_pdf)}** perfumes únicos en el PDF")
                        st.dataframe(df_pdf, use_container_width=True)

                        if st.button("🚀 Sincronizar Catálogo"):
                            df_ex = fetch_df("SELECT id, nombre FROM stock")
                            dict_existentes = {}
                            if not df_ex.empty:
                                dict_existentes = {normalizar_texto(r["nombre"]): r["id"] for _, r in df_ex.iterrows()}
                            
                            engine = get_engine()
                            with engine.begin() as conn:
                                for _, r in df_pdf.iterrows():
                                    nombre_crudo = str(r['nombre'])
                                    nom_norm = normalizar_texto(nombre_crudo)
                                    
                                    if nom_norm in dict_existentes:
                                        conn.execute(
                                            text("UPDATE stock SET costo_usd = :costo, capacidad_ml = :cap WHERE id = :id_prod"),
                                            {"costo": float(r['costo_usd']), "cap": int(r['capacidad_ml']), "id_prod": int(dict_existentes[nom_norm])}
                                        )
                                    else:
                                        conn.execute(
                                            text('''
                                                INSERT INTO stock (nombre, nombre_comercial, tipo, genero, capacidad_ml, botellas_100ml_cerradas, ml_disponibles_abiertos, decants_10ml_preparados, costo_usd, estado, socio_asignado, destacado_portada)
                                                VALUES (:nom, :nom_com, '', 'Unisex', :cap, 0, 0, 0, :costo, 'A pedido', '', FALSE)
                                            '''),
                                            {"nom": nombre_crudo, "nom_com": nombre_crudo, "cap": int(r['capacidad_ml']), "costo": float(r['costo_usd'])}
                                        )

                            st.cache_data.clear()
                            st.success("¡Sincronización completada sin duplicar productos!")
                            st.rerun()
                    else:
                        st.warning("No se encontraron productos o precios válidos dentro del archivo PDF subido.")
                except Exception as e:
                    st.error(f"Error procesando PDF: {e}")

        # --- SECCIÓN: EDITAR / ELIMINAR ---
        elif seccion_admin == "✏️ Editar / Eliminar":
            st.header("✏️ Editar Nombres, Estado, Género, Stock & Destacados")
            df_mod = cargar_datos_stock()

            if not df_mod.empty:
                opciones_mod = [f"ID: {row['id']} | {row['nombre_catalogo']} (Prov: {row['nombre']})" for _, row in df_mod.iterrows()]
                prod_sel = st.selectbox("Selecciona producto a editar:", opciones_mod)
                id_mod = int(prod_sel.split(" | ")[0].replace("ID: ", ""))
                prod_data = df_mod[df_mod['id'] == id_mod].iloc[0]

                marcas_db = df_mod["tipo"].dropna().unique().tolist() if "tipo" in df_mod.columns else []
                lista_categorias_total = sorted(list(set(CATEGORIAS + marcas_db)))
                if "" not in lista_categorias_total:
                    lista_categorias_total = [""] + [c for c in lista_categorias_total if c != ""]

                val_tipo = prod_data.get('tipo', '')
                if pd.isnull(val_tipo) or val_tipo not in lista_categorias_total:
                    val_tipo = ""

                val_gen = prod_data.get('genero', 'Unisex')
                if pd.isnull(val_gen) or val_gen not in GENEROS:
                    val_gen = 'Unisex'

                val_est = prod_data.get('estado', 'A pedido')
                if pd.isnull(val_est) or val_est not in ESTADOS:
                    val_est = 'A pedido'

                val_cap = limpiar_int_ml(prod_data.get('capacidad_ml', 100), 100)
                val_cap_safe = max(10, int(val_cap))
                val_decants = int(prod_data.get('decants_10ml_preparados', 0)) if pd.notnull(prod_data.get('decants_10ml_preparados')) else 0
                val_dest = bool(prod_data.get('destacado_portada', False))

                with st.form("form_edicion"):
                    nuevo_nombre = st.text_input("Nombre Interno (Proveedor)", value=str(prod_data.get('nombre', '')))
                    nuevo_nombre_comercial = st.text_input("Nombre Comercial (Visible en Catálogo)", value=str(prod_data.get('nombre_comercial', '')))
                    
                    col_ed1, col_ed2, col_ed3 = st.columns(3)
                    with col_ed1:
                        nuevo_tipo = st.selectbox("Marca / Categoría", lista_categorias_total, index=lista_categorias_total.index(val_tipo) if val_tipo in lista_categorias_total else 0)
                    with col_ed2:
                        nuevo_genero = st.selectbox("Género", GENEROS, index=GENEROS.index(val_gen) if val_gen in GENEROS else 0)
                    with col_ed3:
                        nueva_capacidad = st.number_input("Capacidad Total en ML", min_value=10, value=val_cap_safe, step=5)

                    nuevo_estado = st.selectbox("Estado", ESTADOS, index=ESTADOS.index(val_est) if val_est in ESTADOS else 0)
                    
                    col_ed_s1, col_ed_s2 = st.columns(2)
                    with col_ed_s1:
                        nuevo_costo = st.number_input("Costo USD", value=float(prod_data['costo_usd']) if pd.notnull(prod_data.get('costo_usd')) else 0.0)
                    with col_ed_s2:
                        nuevo_margen = st.number_input("Margen Custom %", value=float(prod_data['margen_100ml_custom']) if pd.notnull(prod_data.get('margen_100ml_custom')) else float(margen_100_gen))

                    col_ed_b1, col_ed_b2, col_ed_b3 = st.columns(3)
                    with col_ed_b1:
                        nbot = st.number_input("Frascos Cerrados en Stock", min_value=0, value=int(prod_data.get('botellas_100ml_cerradas', 0)))
                    with col_ed_b2:
                        raw_ml_ab = int(prod_data.get('ml_disponibles_abiertos', 0)) if pd.notnull(prod_data.get('ml_disponibles_abiertos')) else 0
                        safe_ml_ab = min(int(nueva_capacidad), max(0, raw_ml_ab))
                        nml = st.number_input("ml Abiertos en Frasco", min_value=0, max_value=int(nueva_capacidad), value=safe_ml_ab)
                    with col_ed_b3:
                        ndec = st.number_input("🧪 Decants 10ml Listos", min_value=0, value=val_decants)
                    
                    val_notas = prod_data['notas_olfativas'] if pd.notnull(prod_data.get('notas_olfativas')) else ""
                    val_img = prod_data['imagen_url'] if pd.notnull(prod_data.get('imagen_url')) else ""
                    
                    nuevas_notas = st.text_input("Notas Olfativas", value=str(val_notas))
                    nueva_img = st.text_input("URL Imagen", value=str(val_img))
                    nuevo_dest_portada = st.checkbox("✦ Destacar en Portada (Escaparate Principal)", value=val_dest)

                    if st.form_submit_button("💾 Guardar Cambios de Stock"):
                        execute_query('''
                            UPDATE stock
                            SET nombre = :nom, nombre_comercial = :nom_com, tipo = :tipo, genero = :gen, capacidad_ml = :cap, estado = :est, costo_usd = :costo, margen_100ml_custom = :marg,
                                botellas_100ml_cerradas = :nbot, ml_disponibles_abiertos = :nml, decants_10ml_preparados = :ndec, 
                                notas_olfativas = :notas, imagen_url = :img, destacado_portada = :dest
                            WHERE id = :idp
                        ''', {"nom": nuevo_nombre, "nom_com": nuevo_nombre_comercial, "tipo": nuevo_tipo, "gen": nuevo_genero, "cap": int(nueva_capacidad), "est": nuevo_estado, "costo": nuevo_costo, "marg": nuevo_margen, "nbot": nbot, "nml": nml, "ndec": ndec, "notas": nuevas_notas, "img": nueva_img, "dest": nuevo_dest_portada, "idp": id_mod})
                        st.success("¡Stock y datos del perfume actualizados correctamente!")
                        st.rerun()

                st.markdown("---")
                confirm_del_prod = st.checkbox("⚠️ ¿Confirmar eliminación?", key=f"chk_del_prod_{id_mod}")
                if st.button(f"🗑️ Eliminar '{prod_data['nombre']}'"):
                    if confirm_del_prod:
                        execute_query("DELETE FROM stock WHERE id = :idp", {"idp": id_mod})
                        execute_query("DELETE FROM ordenes_compra WHERE nombre = :nom", {"nom": prod_data['nombre']})
                        st.success("Perfume eliminado del sistema.")
                        st.rerun()
                    else:
                        st.warning("Marca la casilla '⚠️ ¿Confirmar eliminación?' para borrar este producto.")

            st.markdown("---")
            clave_inv_input = st.text_input("🔑 Clave Master (Vaciar catálogo):", type="password")
            confirm_vaciar_cat = st.checkbox("⚠️ ¿Confirmar eliminación?", key="chk_vaciar_cat_master")
            if st.button("🚨 VACIAR CATALOGO COMPLETO"):
                if clave_inv_input == CLAVE_ADMIN_MASTER and confirm_vaciar_cat:
                    execute_query("DELETE FROM stock")
                    st.success("Catálogo vaciado.")
                    st.rerun()
                else:
                    st.error("Clave incorrecta o casilla de confirmación no marcada.")

        # --- SECCIÓN: HISTORIAL ---
        elif seccion_admin == "📜 Historial":
            st.header("📜 Historial de Ventas por Socio & Anulación de Movimientos")
            df_hist = cargar_historial()

            if not df_hist.empty:
                col_hf1, col_hf2 = st.columns([2, 1])
                with col_hf1:
                    busq_hist_p = st.text_input("🔍 Buscar por perfume o cliente:", placeholder="Ej. Khamrah, Juan...")
                with col_hf2:
                    filtro_socio_hist = st.selectbox("👤 Filtrar por Socio:", ["Todos los Socios"] + SOCIOS)

                df_hist_filt = df_hist.copy()

                if busq_hist_p:
                    df_hist_filt = df_hist_filt[
                        df_hist_filt["perfume"].astype(str).str.contains(busq_hist_p, case=False, na=False) |
                        df_hist_filt["tipo_movimiento"].astype(str).str.contains(busq_hist_p, case=False, na=False)
                    ]

                if filtro_socio_hist != "Todos los Socios":
                    df_hist_filt = df_hist_filt[df_hist_filt["socio"] == filtro_socio_hist]

                st.dataframe(df_hist_filt.drop(columns=['id', 'fecha_dt'], errors='ignore'), use_container_width=True)

                pdf_hist_bytes = generar_pdf_historial_ventas(df_hist_filt, filtro_socio_hist)
                st.download_button(
                    label="📄 Descargar Historial de Ventas (PDF)",
                    data=pdf_hist_bytes,
                    file_name=f"Historial_Ventas_Storia_{filtro_socio_hist.replace(' ', '_')}.pdf",
                    mime="application/pdf"
                )

                st.markdown("---")
                opciones_hist = [f"ID: {row['id']} | {row['fecha']} - {row['perfume']} ({row['tipo_movimiento']})" for _, row in df_hist.iterrows()]
                reg_sel = st.selectbox("Selecciona movimiento a anular / eliminar:", opciones_hist)
                id_h_del = int(reg_sel.split(" | ")[0].replace("ID: ", ""))

                confirm_anular = st.checkbox("⚠️ ¿Confirmar eliminación?", key=f"chk_anular_hist_{id_h_del}")
                if st.button("🔄 Anular Movimiento & Devolver Stock Automáticamente"):
                    if confirm_anular:
                        df_res_h = fetch_df("SELECT id_producto, presentacion, cantidad FROM historial WHERE id = :idh", {"idh": id_h_del})
                        
                        if not df_res_h.empty:
                            r_h = df_res_h.iloc[0]
                            id_p = r_h["id_producto"]
                            pres = r_h["presentacion"]
                            cant = int(r_h["cantidad"]) if pd.notnull(r_h["cantidad"]) and int(r_h["cantidad"]) > 0 else 1
                            
                            if id_p and id_p > 0:
                                df_stock_p = fetch_df("SELECT botellas_100ml_cerradas, ml_disponibles_abiertos, decants_10ml_preparados FROM stock WHERE id = :idp", {"idp": id_p})
                                if not df_stock_p.empty:
                                    r_p = df_stock_p.iloc[0]
                                    bot, ml, dec = int(r_p["botellas_100ml_cerradas"]), int(r_p["ml_disponibles_abiertos"]), int(r_p["decants_10ml_preparados"])
                                    if "Frasco" in str(pres):
                                        execute_query("UPDATE stock SET botellas_100ml_cerradas = :nbot, estado = 'En Stock' WHERE id = :idp", {"nbot": bot + cant, "idp": id_p})
                                    elif "Listo" in str(pres):
                                        execute_query("UPDATE stock SET decants_10ml_preparados = :ndec, estado = 'En Stock' WHERE id = :idp", {"ndec": dec + cant, "idp": id_p})
                                    elif "abierto" in str(pres):
                                        execute_query("UPDATE stock SET ml_disponibles_abiertos = :nml, estado = 'En Stock' WHERE id = :idp", {"nml": ml + (cant * 10), "idp": id_p})

                        execute_query("DELETE FROM historial WHERE id = :idh", {"idh": id_h_del})
                        st.success("¡Movimiento anulado y stock devuelto al inventario automáticamente!")
                        st.rerun()
                    else:
                        st.warning("Marca la casilla para efectuar la anulación.")

                st.markdown("---")
                clave_hist = st.text_input("🔑 Clave Master (Vaciar historial):", type="password")
                confirm_vaciar_hist = st.checkbox("⚠️ ¿Confirmar eliminación?", key="chk_vaciar_hist_master")
                if st.button("🚨 VACIAR HISTORIAL COMPLETO"):
                    if clave_hist == CLAVE_ADMIN_MASTER and confirm_vaciar_hist:
                        execute_query("DELETE FROM historial")
                        st.warning("Historial vaciado.")
                        st.rerun()
                    else:
                        st.error("Clave incorrecta o casilla de confirmación no marcada.")
            else:
                st.info("Sin movimientos en el historial.")

        # --- SECCIÓN: COPIAS DE SEGURIDAD ---
        elif seccion_admin == "💾 Copias de Seguridad":
            st.header("💾 Copias de Seguridad (Backup y Restauración)")

            tab_bk1, tab_bk2 = st.tabs(["📥 Descargar Backup de la App", "📤 Restaurar Copia de Seguridad"])

            with tab_bk1:
                backup_data = {
                    "stock": fetch_df("SELECT * FROM stock").to_dict(orient="records"),
                    "historial": fetch_df("SELECT * FROM historial").to_dict(orient="records"),
                    "config": fetch_df("SELECT * FROM config").to_dict(orient="records"),
                    "clientes_seguimiento": fetch_df("SELECT * FROM clientes_seguimiento").to_dict(orient="records"),
                    "egresos": fetch_df("SELECT * FROM egresos").to_dict(orient="records"),
                    "ordenes_compra": fetch_df("SELECT * FROM ordenes_compra").to_dict(orient="records")
                }
                json_bytes = json.dumps(backup_data, indent=4, ensure_ascii=False).encode('utf-8')
                
                st.download_button(
                    label="⬇️ Descargar Copia de Seguridad Completa (.json)",
                    data=json_bytes,
                    file_name=f"Backup_Storia_{datetime.now().strftime('%Y_%m_%d_%H%M')}.json",
                    mime="application/json"
                )

            with tab_bk2:
                uploaded_backup = st.file_uploader("Selecciona el archivo de Backup (.json):", type=["json"])

                if uploaded_backup is not None:
                    try:
                        data_restaurar = json.load(uploaded_backup)
                        
                        st.write("📋 **Contenido detectado:**")
                        for t_name, rows_t in data_restaurar.items():
                            st.write(f"- Tabla **{t_name}**: {len(rows_t)} registros.")

                        confirm_restore = st.checkbox("⚠️ Confirmar restauración completa", key="chk_confirm_restore")

                        if st.button("🚀 Restaurar Copia de Seguridad"):
                            if confirm_restore:
                                engine = get_engine()
                                with engine.begin() as conn:
                                    if "stock" in data_restaurar:
                                        conn.execute(text("DELETE FROM stock"))
                                        for r in data_restaurar["stock"]:
                                            q_stock = (
                                                "INSERT INTO stock (id, nombre, nombre_comercial, tipo, genero, capacidad_ml, "
                                                "botellas_100ml_cerradas, ml_disponibles_abiertos, decants_10ml_preparados, "
                                                "costo_usd, margen_100ml_custom, estado, socio_asignado, monto_senado_ars, "
                                                "cliente_senado, notas_olfativas, imagen_url, destacado_portada) "
                                                "VALUES (:id, :nombre, :nombre_comercial, :tipo, :genero, :capacidad_ml, "
                                                ":botellas_100ml_cerradas, :ml_disponibles_abiertos, :decants_10ml_preparados, "
                                                ":costo_usd, :margen_100ml_custom, :estado, :socio_asignado, :monto_senado_ars, "
                                                ":cliente_senado, :notas_olfativas, :imagen_url, :destacado_portada)"
                                            )
                                            conn.execute(
                                                text(q_stock),
                                                {
                                                    "id": r.get("id"),
                                                    "nombre": str(r.get("nombre", "")),
                                                    "nombre_comercial": str(r.get("nombre_comercial", r.get("nombre", ""))),
                                                    "tipo": str(r.get("tipo", "")),
                                                    "genero": str(r.get("genero", "Unisex")),
                                                    "capacidad_ml": int(r.get("capacidad_ml", 100)),
                                                    "botellas_100ml_cerradas": int(r.get("botellas_100ml_cerradas", 0)),
                                                    "ml_disponibles_abiertos": int(r.get("ml_disponibles_abiertos", 0)),
                                                    "decants_10ml_preparados": int(r.get("decants_10ml_preparados", 0)),
                                                    "costo_usd": float(r.get("costo_usd", 0.0)),
                                                    "margen_100ml_custom": r.get("margen_100ml_custom"),
                                                    "estado": str(r.get("estado", "A pedido")),
                                                    "socio_asignado": str(r.get("socio_asignado", "")),
                                                    "monto_senado_ars": float(r.get("monto_senado_ars", 0.0)),
                                                    "cliente_senado": str(r.get("cliente_senado", "")),
                                                    "notas_olfativas": str(r.get("notas_olfativas", "")),
                                                    "imagen_url": str(r.get("imagen_url", "")),
                                                    "destacado_portada": bool(r.get("destacado_portada", False))
                                                }
                                            )

                                    if "historial" in data_restaurar:
                                        conn.execute(text("DELETE FROM historial"))
                                        for r in data_restaurar["historial"]:
                                            q_hist = (
                                                "INSERT INTO historial (id, fecha, perfume, socio, tipo_movimiento, "
                                                "monto_ingreso_ars, id_producto, presentacion, cantidad) "
                                                "VALUES (:id, :fecha, :perfume, :socio, :tipo_movimiento, "
                                                ":monto_ingreso_ars, :id_producto, :presentacion, :cantidad)"
                                            )
                                            conn.execute(
                                                text(q_hist),
                                                {
                                                    "id": r.get("id"),
                                                    "fecha": str(r.get("fecha", "")),
                                                    "perfume": str(r.get("perfume", "")),
                                                    "socio": str(r.get("socio", "")),
                                                    "tipo_movimiento": str(r.get("tipo_movimiento", "")),
                                                    "monto_ingreso_ars": float(r.get("monto_ingreso_ars", 0.0)),
                                                    "id_producto": int(r.get("id_producto", 0)),
                                                    "presentacion": str(r.get("presentacion", "")),
                                                    "cantidad": int(r.get("cantidad", 1))
                                                }
                                            )

                                    if "egresos" in data_restaurar:
                                        conn.execute(text("DELETE FROM egresos"))
                                        for r in data_restaurar["egresos"]:
                                            q_egr = (
                                                "INSERT INTO egresos (id, fecha, categoria, descripcion, monto_ars, socio_registra) "
                                                "VALUES (:id, :fecha, :categoria, :descripcion, :monto_ars, :socio_registra)"
                                            )
                                            conn.execute(
                                                text(q_egr),
                                                {
                                                    "id": r.get("id"),
                                                    "fecha": str(r.get("fecha", "")),
                                                    "categoria": str(r.get("categoria", "")),
                                                    "descripcion": str(r.get("descripcion", "")),
                                                    "monto_ars": float(r.get("monto_ars", 0.0)),
                                                    "socio_registra": str(r.get("socio_registra", ""))
                                                }
                                            )

                                    if "clientes_seguimiento" in data_restaurar:
                                        conn.execute(text("DELETE FROM clientes_seguimiento"))
                                        for r in data_restaurar["clientes_seguimiento"]:
                                            q_seg = (
                                                "INSERT INTO clientes_seguimiento (id, fecha_compra, cliente_nombre, cliente_celular, "
                                                "socio_vendedor, perfume, presentacion, dias_estimados, fecha_recordatorio, estado) "
                                                "VALUES (:id, :fecha_compra, :cliente_nombre, :cliente_celular, "
                                                ":socio_vendedor, :perfume, :presentacion, :dias_estimados, :fecha_recordatorio, :estado)"
                                            )
                                            conn.execute(
                                                text(q_seg),
                                                {
                                                    "id": r.get("id"),
                                                    "fecha_compra": str(r.get("fecha_compra", "")),
                                                    "cliente_nombre": str(r.get("cliente_nombre", "")),
                                                    "cliente_celular": str(r.get("cliente_celular", "")),
                                                    "socio_vendedor": str(r.get("socio_vendedor", "")),
                                                    "perfume": str(r.get("perfume", "")),
                                                    "presentacion": str(r.get("presentacion", "")),
                                                    "dias_estimados": int(r.get("dias_estimados", 90)),
                                                    "fecha_recordatorio": str(r.get("fecha_recordatorio", "")),
                                                    "estado": str(r.get("estado", "Pendiente"))
                                                }
                                            )

                                st.cache_data.clear()
                                st.success("🎉 ¡Todos los datos de la copia de seguridad se restauraron en Supabase sin errores!")
                                st.rerun()
                            else:
                                st.warning("Manda la marca de confirmación.")
                    except Exception as err_bk:
                        st.error(f"Error restaurando la copia: {err_bk}")
