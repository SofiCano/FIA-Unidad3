from bs4 import BeautifulSoup

from crawler import extract_internal_links, extract_record, save_csv


HTML = """
<html><head>
<meta property="og:title" content="Cowboy Bebop">
<meta name="description" content="Un grupo de cazarrecompensas viaja por el espacio.">
</head><body>
<h1>Cowboy Bebop</h1>
<div class="genres"><a>Acción</a><a>Drama</a></div>
<a href="/anime/naruto#intro">Naruto</a><a href="https://otro.example/anime">Fuera</a>
</body></html>
"""


def test_extracts_record_and_internal_links(tmp_path):
    soup = BeautifulSoup(HTML, "html.parser")
    record = extract_record(soup, "https://example.com/anime/cowboy-bebop/")
    links = list(extract_internal_links(soup, record.url, "example.com"))

    assert record is not None
    assert record.titulo == "Cowboy Bebop"
    assert record.resumen.startswith("Un grupo")
    assert record.genero == "Acción, Drama"
    assert links == ["https://example.com/anime/naruto"]

    output = save_csv([record], tmp_path / "Dataset_Animes.csv")
    assert output.read_text(encoding="utf-8-sig").splitlines()[0] == "titulo,resumen,genero,url"
