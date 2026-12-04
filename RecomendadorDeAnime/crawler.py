"""Motor de rastreo para construir un dataset de anime desde un sitio web."""

from __future__ import annotations

import csv
import re
import time
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urldefrag, urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


@dataclass(frozen=True)
class AnimeRecord:
    titulo: str
    resumen: str
    genero: str
    url: str


ProgressCallback = Callable[[int, int, str], None]


class AnimeCrawler:
    """Explora enlaces internos y extrae metadatos de páginas de anime."""

    def __init__(
        self,
        seed_url: str,
        target_rows: int = 500,
        delay_seconds: float = 0.8,
        timeout_seconds: int = 20,
        max_pages: int | None = None,
    ) -> None:
        parsed = urlparse(seed_url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("La URL inicial debe comenzar con http:// o https://")
        if not 500 <= target_rows <= 1000:
            raise ValueError("La cantidad de filas debe estar entre 500 y 1000")

        self.seed_url = canonicalize_url(seed_url)
        self.target_rows = target_rows
        self.delay_seconds = max(0.0, delay_seconds)
        self.timeout_seconds = timeout_seconds
        self.max_pages = max_pages or max(target_rows * 8, 1000)
        self.domain = urlparse(self.seed_url).netloc.lower()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "AnimeDatasetCrawler/1.0 "
                    "(educational project; contact site owner before crawling)"
                )
            }
        )
        self.robots = self._load_robots()

    def _load_robots(self) -> RobotFileParser | None:
        robots_url = urljoin(self.seed_url, "/robots.txt")
        parser = RobotFileParser(robots_url)
        try:
            response = self.session.get(robots_url, timeout=self.timeout_seconds)
            if response.ok:
                parser.parse(response.text.splitlines())
                return parser
        except requests.RequestException:
            pass
        return None

    def crawl(self, progress: ProgressCallback | None = None) -> list[AnimeRecord]:
        queue: deque[str] = deque([self.seed_url])
        queued = {self.seed_url}
        visited: set[str] = set()
        records: list[AnimeRecord] = []
        known_titles: set[str] = set()

        while queue and len(visited) < self.max_pages and len(records) < self.target_rows:
            current_url = queue.popleft()
            if current_url in visited:
                continue
            visited.add(current_url)

            if self.robots and not self.robots.can_fetch(self.session.headers["User-Agent"], current_url):
                if progress:
                    progress(len(records), len(visited), "Bloqueado por robots.txt")
                continue

            try:
                response = self.session.get(current_url, timeout=self.timeout_seconds)
                response.raise_for_status()
            except requests.RequestException as exc:
                if progress:
                    progress(len(records), len(visited), f"Error: {type(exc).__name__}")
                continue

            content_type = response.headers.get("content-type", "").lower()
            if "html" not in content_type:
                continue

            soup = BeautifulSoup(response.text, "html.parser")
            record = extract_record(soup, current_url)
            if (
                record
                and is_probable_anime_page(record)
                and record.titulo.casefold() not in known_titles
            ):
                records.append(record)
                known_titles.add(record.titulo.casefold())

            for link in extract_internal_links(soup, current_url, self.domain):
                if link not in queued and link not in visited:
                    queue.append(link)
                    queued.add(link)

            if progress:
                progress(len(records), len(visited), f"Visitando: {record.titulo if record else current_url}")
            if queue and self.delay_seconds:
                time.sleep(self.delay_seconds)

        return records[: self.target_rows]


def canonicalize_url(url: str) -> str:
    clean_url, _ = urldefrag(url.strip())
    parsed = urlparse(clean_url)
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, ""))


def clean_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def first_text(soup: BeautifulSoup, selectors: Iterable[str]) -> str:
    for selector in selectors:
        element = soup.select_one(selector)
        if element:
            text = clean_text(element.get("content") or element.get_text(" ", strip=True))
            if text:
                return text
    return ""


def extract_record(soup: BeautifulSoup, url: str) -> AnimeRecord | None:
    title = first_text(
        soup,
        [
            'meta[property="og:title"]',
            'meta[name="twitter:title"]',
            "h1",
            "h2",
            "title",
        ],
    )
    summary = first_text(
        soup,
        [
            'meta[property="og:description"]',
            'meta[name="description"]',
            '[itemprop="description"]',
            '[class*="synopsis"]',
            '[class*="summary"]',
            '[class*="description"]',
            '[class*="plot"]',
        ],
    )

    genre_values: list[str] = []
    for selector in (
        '[itemprop="genre"]',
        '[class*="genre"] a',
        '[class*="genres"] a',
        '[class*="tag"] a',
    ):
        for element in soup.select(selector):
            value = clean_text(element.get("content") or element.get_text(" ", strip=True))
            if value and value.casefold() not in {item.casefold() for item in genre_values}:
                genre_values.append(value)
    if not genre_values:
        keywords = first_text(soup, ['meta[name="keywords"]'])
        genre_values = [item.strip() for item in keywords.split(",") if item.strip()][:8]

    if not title:
        return None
    return AnimeRecord(title[:250], summary[:2000], ", ".join(genre_values)[:500], canonicalize_url(url))


def is_probable_anime_page(record: AnimeRecord) -> bool:
    path = urlparse(record.url).path.casefold()
    title = record.titulo.casefold()
    blocked_titles = {
        "inicio",
        "home",
        "login",
        "register",
        "registro",
        "contacto",
        "contact",
    }
    blocked_path_parts = {
        "directorio",
        "directory",
        "horario",
        "pedidos",
        "terms-of-service",
        "privacy-policy",
        "contact-us",
        "about-us",
    }
    episode_markers = ("episodio", "episode", "capitulo", "chapter")
    path_parts = {part for part in path.split("/") if part}
    if path_parts & blocked_path_parts or any(marker in path for marker in episode_markers):
        return False
    if len(record.titulo) < 2 or title in blocked_titles:
        return False
    return len(f"{record.titulo} {record.resumen} {record.genero}") >= 12


def extract_internal_links(soup: BeautifulSoup, base_url: str, domain: str) -> Iterable[str]:
    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "").strip()
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        candidate = canonicalize_url(urljoin(base_url, href))
        parsed = urlparse(candidate)
        if parsed.scheme in {"http", "https"} and parsed.netloc.lower() == domain:
            if not re.search(r"\.(?:jpg|jpeg|png|gif|webp|svg|pdf|zip|css|js)(?:$|\?)", parsed.path, re.I):
                yield candidate


def save_csv(records: Iterable[AnimeRecord], output_path: str | Path = "Dataset_Animes.csv") -> Path:
    path = Path(output_path)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=["titulo", "resumen", "genero", "url"])
        writer.writeheader()
        writer.writerows(asdict(record) for record in records)
    return path
