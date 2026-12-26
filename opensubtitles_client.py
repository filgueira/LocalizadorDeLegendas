"""Cliente para pesquisa e download de legendas via OpenSubtitles."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import os
from pathlib import Path
import re
import struct
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
import json

API_BASE = "https://rest.opensubtitles.org/search"
USER_AGENT = "TemporaryUserAgent"
REQUEST_TIMEOUT = 15

LANGUAGE_PRESETS: dict[str, list[str]] = {
    "Português (BR + PT)": ["pob", "por"],
    "Português (Brasil)": ["pob"],
    "Português (Portugal)": ["por"],
    "Inglês": ["eng"],
    "Espanhol": ["spa"],
    "Todos os Idiomas": ["all"],
}


class OpenSubtitlesError(Exception):
    """Erro ao comunicar com o serviço OpenSubtitles."""


def compute_opensubtitles_hash(file_path: str | Path) -> tuple[str | None, int | None]:
    """Calcula o hash padrão de 64 bits do OpenSubtitles e o tamanho do ficheiro.

    Retorna (None, None) se o ficheiro não existir ou tiver menos de 128 KB.
    """
    path = Path(file_path)
    if not path.is_file():
        return None, None

    longlong_format = "<q"  # little-endian 64-bit signed
    byte_size = struct.calcsize(longlong_format)
    chunk_size = 65536  # 64 KB

    file_size = path.stat().st_size
    if file_size < chunk_size * 2:
        return None, None

    total = file_size
    with path.open("rb") as f:
        for _ in range(chunk_size // byte_size):
            buf = f.read(byte_size)
            (value,) = struct.unpack(longlong_format, buf)
            total = (total + value) & 0xFFFFFFFFFFFFFFFF

        f.seek(max(0, file_size - chunk_size), os.SEEK_SET)
        for _ in range(chunk_size // byte_size):
            buf = f.read(byte_size)
            (value,) = struct.unpack(longlong_format, buf)
            total = (total + value) & 0xFFFFFFFFFFFFFFFF

    return f"{total:016x}", file_size


def clean_query_text(raw_text: str) -> str:
    """Limpa o nome de um ficheiro de vídeo para melhorar a pesquisa textual."""
    text = raw_text.strip()
    if not text:
        return ""

    # Remove extensão de vídeo se presente
    text = re.sub(
        r"\.(mkv|mp4|avi|mov|wmv|m4v|ts|webm|flv)$",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # Substitui pontos e underscores por espaços
    text = re.sub(r"[._]+", " ", text)
    # Remove colchetes/tags comuns no final se houver espaços extras
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_season_episode(text: str) -> tuple[int | None, int | None]:
    """Extrai temporada e episódio de strings como S01E02 ou 1x02."""
    match = re.search(r"\bS(\d{1,2})E(\d{1,3})\b", text, flags=re.IGNORECASE)
    if match:
        return int(match.group(1)), int(match.group(2))

    match_alt = re.search(r"\b(\d{1,2})x(\d{1,3})\b", text, flags=re.IGNORECASE)
    if match_alt:
        return int(match_alt.group(1)), int(match_alt.group(2))

    return None, None


def _build_search_url(params: dict[str, str]) -> str:
    """Constrói a URL da API REST do OpenSubtitles com parâmetros em ordem alfabética."""
    ordered_parts = []
    for key in sorted(params.keys()):
        val = params[key]
        if val == "":
            continue
        encoded = urllib.parse.quote(str(val), safe="")
        ordered_parts.append(f"{key}-{encoded}")
    return f"{API_BASE}/" + "/".join(ordered_parts)


def _fetch_json(url: str) -> list[dict[str, Any]]:
    """Executa uma requisição GET e devolve a lista JSON."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            if isinstance(data, list):
                return data
            return []
    except urllib.error.HTTPError as exc:
        raise OpenSubtitlesError(
            f"Erro HTTP {exc.code} ao consultar o OpenSubtitles."
        ) from exc
    except urllib.error.URLError as exc:
        raise OpenSubtitlesError(
            f"Falha de ligação ao OpenSubtitles: {exc.reason}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise OpenSubtitlesError("Resposta inválida do servidor OpenSubtitles.") from exc


def search_subtitles(
    query: str,
    languages: list[str],
    file_path: str | Path | None = None,
    season: int | None = None,
    episode: int | None = None,
) -> list[dict[str, Any]]:
    """Pesquisa legendas no OpenSubtitles por hash do ficheiro e/ou texto."""
    cleaned_query = clean_query_text(query)
    if not cleaned_query and not file_path:
        raise ValueError("Informe o nome da série/filme ou selecione um ficheiro.")

    urls_to_fetch: list[str] = []

    # 1) Pesquisa por hash exato se um ficheiro válido foi fornecido
    if file_path:
        movie_hash, movie_size = compute_opensubtitles_hash(file_path)
        if movie_hash and movie_size:
            for lang in languages:
                urls_to_fetch.append(
                    _build_search_url(
                        {
                            "moviebytesize": str(movie_size),
                            "moviehash": movie_hash,
                            "sublanguageid": lang,
                        }
                    )
                )
        if not cleaned_query:
            cleaned_query = clean_query_text(Path(file_path).stem)

    # 2) Pesquisa textual
    if cleaned_query:
        for lang in languages:
            params: dict[str, str] = {
                "query": cleaned_query,
                "sublanguageid": lang,
            }
            if episode is not None:
                params["episode"] = str(episode)
            if season is not None:
                params["season"] = str(season)
            urls_to_fetch.append(_build_search_url(params))

    all_results: list[dict[str, Any]] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=min(4, max(1, len(urls_to_fetch)))) as pool:
        futures = {pool.submit(_fetch_json, url): url for url in urls_to_fetch}
        for future in as_completed(futures):
            try:
                all_results.extend(future.result())
            except OpenSubtitlesError as exc:
                errors.append(str(exc))

    if not all_results and errors:
        raise OpenSubtitlesError(errors[0])

    # Deduplica por IDSubtitleFile mantendo correspondência por hash com prioridade
    deduped: dict[str, dict[str, Any]] = {}
    for item in all_results:
        sub_id = str(item.get("IDSubtitleFile") or item.get("IDSubtitle") or "")
        if not sub_id:
            continue
        existing = deduped.get(sub_id)
        if existing is None:
            deduped[sub_id] = item
        elif item.get("MatchedBy") == "moviehash" and existing.get("MatchedBy") != "moviehash":
            deduped[sub_id] = item

    def sort_key(entry: dict[str, Any]) -> tuple[int, int]:
        is_hash = 1 if entry.get("MatchedBy") == "moviehash" else 0
        try:
            downloads = int(entry.get("SubDownloadsCnt") or 0)
        except (TypeError, ValueError):
            downloads = 0
        return (is_hash, downloads)

    return sorted(deduped.values(), key=sort_key, reverse=True)


def fetch_subtitle_bytes(sub_download_link: str) -> bytes:
    """Baixa e descomprime os bytes da legenda a partir de SubDownloadLink (.gz)."""
    if not sub_download_link:
        raise OpenSubtitlesError("Link de download indisponível para esta legenda.")

    req = urllib.request.Request(
        sub_download_link,
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise OpenSubtitlesError(
            f"Erro HTTP {exc.code} ao baixar a legenda."
        ) from exc
    except urllib.error.URLError as exc:
        raise OpenSubtitlesError(
            f"Falha de ligação ao baixar a legenda: {exc.reason}"
        ) from exc

    try:
        return gzip.decompress(raw)
    except OSError:
        # Caso o servidor devolva texto plano em vez de gzip
        return raw


def download_subtitle(sub_download_link: str, dest_path: str | Path) -> Path:
    """Baixa a legenda e grava no caminho de destino."""
    content = fetch_subtitle_bytes(sub_download_link)
    target = Path(dest_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target


def preview_subtitle(sub_download_link: str, max_lines: int = 50) -> str:
    """Descarrega e devolve as primeiras linhas da legenda para pré-visualização."""
    raw = fetch_subtitle_bytes(sub_download_link)
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")

    lines = text.splitlines()
    snippet = "\n".join(lines[:max_lines])
    if len(lines) > max_lines:
        snippet += f"\n\n... ({len(lines) - max_lines} linhas restantes)"
    return snippet
