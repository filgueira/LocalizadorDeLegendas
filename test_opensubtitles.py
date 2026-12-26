"""Testes unitários e de integração leve para o LocalizaLegendas."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from opensubtitles_client import (
    clean_query_text,
    compute_opensubtitles_hash,
    download_subtitle,
    extract_season_episode,
    search_subtitles,
)


class TestOpenSubtitlesClient(unittest.TestCase):
    def test_clean_query_text(self) -> None:
        self.assertEqual(
            clean_query_text("Breaking.Bad.S01E01.1080p.BluRay.mkv"),
            "Breaking Bad S01E01 1080p BluRay",
        )
        self.assertEqual(
            clean_query_text("  the_bear_1x02.mp4 "),
            "the bear 1x02",
        )

    def test_extract_season_episode(self) -> None:
        self.assertEqual(extract_season_episode("Breaking.Bad.S01E05.mkv"), (1, 5))
        self.assertEqual(extract_season_episode("The.Bear.2x10.1080p"), (2, 10))
        self.assertEqual(extract_season_episode("Inception.2010.mkv"), (None, None))

    def test_compute_opensubtitles_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            small_file = Path(tmpdir) / "tiny.mkv"
            small_file.write_bytes(b"abc")
            self.assertEqual(compute_opensubtitles_hash(small_file), (None, None))

            valid_file = Path(tmpdir) / "sample.mkv"
            valid_file.write_bytes(b"\x01" * (200 * 1024))
            file_hash, file_size = compute_opensubtitles_hash(valid_file)
            self.assertIsNotNone(file_hash)
            self.assertEqual(len(file_hash), 16)
            self.assertEqual(file_size, 200 * 1024)

    def test_live_search_and_download(self) -> None:
        results = search_subtitles("Breaking Bad S01E01", ["pob"])
        self.assertGreater(len(results), 0)
        first = results[0]
        self.assertIn("SubDownloadLink", first)

        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "test.srt"
            saved = download_subtitle(first["SubDownloadLink"], dest)
            self.assertTrue(saved.exists())
            self.assertGreater(saved.stat().st_size, 100)


if __name__ == "__main__":
    unittest.main()
