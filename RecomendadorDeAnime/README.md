# Anime Dataset Crawler

Crawler en Python con interfaz Streamlit para explorar un sitio de anime y generar `Dataset_Animes.csv` con las columnas `titulo`, `resumen`, `genero` y `url`.

## Instalación en Windows

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Ejecutar la interfaz

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Abre la dirección local que muestra Streamlit, pega una URL de una ficha o catálogo de anime y selecciona entre 500 y 1000 filas.

## Cómo funciona

- Sigue enlaces internos del mismo dominio y elimina fragmentos y duplicados.
- Extrae título, resumen y géneros mediante metadatos Open Graph, `meta`, `h1` y clases comunes.
- Respeta `robots.txt`, usa un User-Agent identificable y aplica una pausa entre solicitudes.
- Ignora recursos que no son HTML y limita el número de páginas visitadas.
- Si el sitio usa selectores totalmente personalizados o carga el contenido sólo con JavaScript, hay que adaptar `extract_record` o usar una fuente HTML accesible.

Usa el crawler únicamente con sitios cuyo contenido puedas recopilar y de acuerdo con sus condiciones de uso.
