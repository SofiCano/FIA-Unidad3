from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import streamlit as st

from crawler import AnimeCrawler, save_csv

st.set_page_config(page_title="Anime Dataset Crawler", page_icon="◈", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Space+Grotesk:wght@500;700&display=swap');
    :root { --ink: #17212b; --muted: #64748b; --accent: #e85d3f; --paper: #fffaf3; --line: #eadfd1; }
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; color: var(--ink); }
    .stApp { background: radial-gradient(circle at 88% 4%, #ffd8bd 0, transparent 26%), linear-gradient(135deg, #fffaf3 0%, #f4f7f2 100%); }
    h1, h2, h3 { font-family: 'Space Grotesk', sans-serif; letter-spacing: 0; }
    .hero { border-bottom: 1px solid var(--line); padding: 2rem 0 1.35rem; margin-bottom: 1.25rem; }
    .eyebrow { color: var(--accent); font-size: .78rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    .hero h1 { font-size: clamp(2.2rem, 5vw, 4.7rem); line-height: .96; margin: .35rem 0 .8rem; max-width: 760px; }
    .hero p { color: var(--muted); font-size: 1.08rem; max-width: 680px; }
    [data-testid="stMetric"] { background: rgba(255,255,255,.62); border: 1px solid var(--line); padding: .8rem; }
    .stButton > button { background: var(--accent); color: white; border: 0; border-radius: 6px; font-weight: 700; min-height: 2.8rem; }
    .stButton > button:hover { background: #c94d32; color: white; }
    .note { color: var(--muted); font-size: .88rem; }
    </style>
    <div class="hero">
      <div class="eyebrow">Herramienta de investigación</div>
      <h1>Construye tu universo de anime.</h1>
      <p>Explora enlaces relacionados, extrae metadatos de cada ficha y descarga un dataset listo para analizar.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Configuración")
    seed_url = st.text_input("URL inicial", placeholder="https://ejemplo.com/anime/one-piece")
    target_rows = st.slider("Filas objetivo", min_value=500, max_value=1000, value=500, step=50)
    delay = st.slider("Pausa entre solicitudes (segundos)", min_value=0.0, max_value=3.0, value=0.8, step=0.1)
    timeout = st.number_input("Tiempo máximo por página (segundos)", min_value=5, max_value=60, value=20)
    start = st.button("Iniciar rastreo", use_container_width=True)
    st.markdown('<p class="note">Usa sitios donde tengas permiso de recopilar datos. El crawler respeta robots.txt y se limita al dominio de la URL inicial.</p>', unsafe_allow_html=True)

if "records" not in st.session_state:
    st.session_state.records = []
if "output_path" not in st.session_state:
    st.session_state.output_path = None

st.subheader("Estado del dataset")
metric_col, status_col = st.columns([1, 2])
with metric_col:
    st.metric("Registros capturados", len(st.session_state.records))
with status_col:
    status = "Listo para iniciar" if not start else "Rastreando..."
    st.info(status)

if start:
    progress_bar = st.progress(0, text="Preparando rastreo...")
    status_box = st.empty()
    try:
        crawler = AnimeCrawler(seed_url, target_rows, delay, int(timeout))

        def update_progress(found: int, visited: int, message: str) -> None:
            progress_bar.progress(min(found / target_rows, 1.0), text=f"{found}/{target_rows} fichas | {visited} páginas visitadas")
            status_box.caption(message)

        st.session_state.records = crawler.crawl(update_progress)
        output = save_csv(st.session_state.records, Path("Dataset_Animes.csv"))
        st.session_state.output_path = output
        progress_bar.progress(min(len(st.session_state.records) / target_rows, 1.0), text=f"Finalizado: {len(st.session_state.records)} registros")
        if len(st.session_state.records) < target_rows:
            st.warning("El sitio terminó sus enlaces disponibles antes de alcanzar la meta. Puedes probar otra URL o aumentar el alcance del sitio.")
        else:
            st.success("Dataset completado.")
    except ValueError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"No se pudo completar el rastreo: {exc}")

if st.session_state.records:
    st.subheader("Vista previa")
    st.dataframe([asdict(record) for record in st.session_state.records], use_container_width=True, hide_index=True)
    csv_path = st.session_state.output_path or Path("Dataset_Animes.csv")
    csv_bytes = Path(csv_path).read_bytes() if Path(csv_path).exists() else b""
    st.download_button("Descargar Dataset_Animes.csv", data=csv_bytes, file_name="Dataset_Animes.csv", mime="text/csv")
