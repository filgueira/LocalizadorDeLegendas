"""Aplicativo desktop LocalizaLegendas para buscar e baixar legendas no OpenSubtitles."""

from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from opensubtitles_client import (
    LANGUAGE_PRESETS,
    OpenSubtitlesError,
    clean_query_text,
    download_subtitle,
    extract_season_episode,
    preview_subtitle,
    search_subtitles,
)

VIDEO_FILETYPES = [
    (
        "Ficheiros de Vídeo",
        "*.mkv *.mp4 *.avi *.mov *.wmv *.m4v *.ts *.webm *.flv",
    ),
    ("Todos os Ficheiros", "*.*"),
]

# Paleta escura moderna
BG_ROOT = "#0f172a"
BG_CARD = "#1e293b"
BG_INPUT = "#0b1220"
BG_HOVER = "#334155"
ACCENT = "#38bdf8"
ACCENT_PRIMARY = "#6366f1"
ACCENT_PRIMARY_HOVER = "#4f46e5"
TEXT_PRIMARY = "#f8fafc"
TEXT_MUTED = "#94a3b8"
BORDER = "#334155"


class LocalizaLegendasApp:
    """Janela principal do aplicativo LocalizaLegendas."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("LocalizaLegendas — OpenSubtitles")
        self.root.geometry("1080x680")
        self.root.minsize(860, 540)
        self.root.configure(bg=BG_ROOT)

        self.selected_video_path: Path | None = None
        self.results: list[dict] = []
        self._busy = False

        self.query_var = tk.StringVar()
        self.language_var = tk.StringVar(value="Português (BR + PT)")
        self.season_var = tk.StringVar()
        self.episode_var = tk.StringVar()
        self.file_label_var = tk.StringVar(
            value="Nenhum ficheiro de vídeo selecionado (pesquisa por nome)"
        )
        self.status_var = tk.StringVar(
            value="Pronto. Digite o nome da série/ficheiro ou selecione um vídeo."
        )

        self._configure_styles()
        self._build_ui()

    def _configure_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=BG_ROOT, foreground=TEXT_PRIMARY, font=("Segoe UI", 10))
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("Root.TFrame", background=BG_ROOT)

        style.configure(
            "Title.TLabel",
            background=BG_ROOT,
            foreground=TEXT_PRIMARY,
            font=("Segoe UI", 16, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=BG_ROOT,
            foreground=TEXT_MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "CardLabel.TLabel",
            background=BG_CARD,
            foreground=TEXT_MUTED,
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "FileInfo.TLabel",
            background=BG_CARD,
            foreground=ACCENT,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Status.TLabel",
            background=BG_CARD,
            foreground=TEXT_MUTED,
            font=("Segoe UI", 9),
        )

        style.configure(
            "Primary.TButton",
            background=ACCENT_PRIMARY,
            foreground=TEXT_PRIMARY,
            borderwidth=0,
            padding=(14, 8),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Primary.TButton",
            background=[("active", ACCENT_PRIMARY_HOVER), ("disabled", BG_HOVER)],
        )

        style.configure(
            "Secondary.TButton",
            background=BG_HOVER,
            foreground=TEXT_PRIMARY,
            borderwidth=0,
            padding=(12, 7),
            font=("Segoe UI", 9),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#475569"), ("disabled", BG_CARD)],
        )

        style.configure(
            "Dark.TEntry",
            fieldbackground=BG_INPUT,
            foreground=TEXT_PRIMARY,
            insertcolor=TEXT_PRIMARY,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=(8, 6),
        )

        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_HOVER,
            foreground=TEXT_PRIMARY,
            arrowcolor=TEXT_PRIMARY,
            bordercolor=BORDER,
            padding=(6, 5),
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", TEXT_PRIMARY)],
        )

        style.configure(
            "Treeview",
            background=BG_INPUT,
            foreground=TEXT_PRIMARY,
            fieldbackground=BG_INPUT,
            borderwidth=0,
            rowheight=28,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background=BG_CARD,
            foreground=ACCENT,
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
            padding=(6, 6),
        )
        style.map(
            "Treeview",
            background=[("selected", ACCENT_PRIMARY)],
            foreground=[("selected", TEXT_PRIMARY)],
        )
        style.map(
            "Treeview.Heading",
            background=[("active", BG_HOVER)],
        )

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, style="Root.TFrame", padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        # Cabeçalho
        header = ttk.Frame(container, style="Root.TFrame")
        header.pack(fill=tk.X, pady=(0, 12))
        ttk.Label(header, text="LocalizaLegendas", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(
            header,
            text="Pesquisa e download direto via OpenSubtitles.org",
            style="Subtitle.TLabel",
        ).pack(side=tk.LEFT, padx=(12, 0), pady=(6, 0))

        # Cartão de pesquisa
        search_card = ttk.Frame(container, style="Card.TFrame", padding=14)
        search_card.pack(fill=tk.X, pady=(0, 12))

        row1 = ttk.Frame(search_card, style="Card.TFrame")
        row1.pack(fill=tk.X)

        ttk.Label(
            row1,
            text="Nome da Série / Filme / Ficheiro:",
            style="CardLabel.TLabel",
        ).pack(anchor=tk.W, pady=(0, 4))

        input_row = ttk.Frame(row1, style="Card.TFrame")
        input_row.pack(fill=tk.X)

        self.query_entry = ttk.Entry(
            input_row,
            textvariable=self.query_var,
            style="Dark.TEntry",
            font=("Segoe UI", 10),
        )
        self.query_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.query_entry.bind("<Return>", lambda _e: self.on_search())
        self.query_entry.focus_set()

        self.pick_btn = ttk.Button(
            input_row,
            text="Selecionar Ficheiro...",
            style="Secondary.TButton",
            command=self.on_pick_file,
        )
        self.pick_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.search_btn = ttk.Button(
            input_row,
            text="Pesquisar",
            style="Primary.TButton",
            command=self.on_search,
        )
        self.search_btn.pack(side=tk.LEFT)

        # Linha de filtros
        row2 = ttk.Frame(search_card, style="Card.TFrame")
        row2.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(row2, text="Idioma:", style="CardLabel.TLabel").pack(side=tk.LEFT)
        self.lang_combo = ttk.Combobox(
            row2,
            textvariable=self.language_var,
            values=list(LANGUAGE_PRESETS.keys()),
            state="readonly",
            width=22,
            style="Dark.TCombobox",
        )
        self.lang_combo.pack(side=tk.LEFT, padx=(6, 16))

        ttk.Label(row2, text="Temp.:", style="CardLabel.TLabel").pack(side=tk.LEFT)
        ttk.Entry(
            row2,
            textvariable=self.season_var,
            width=5,
            style="Dark.TEntry",
        ).pack(side=tk.LEFT, padx=(6, 12))

        ttk.Label(row2, text="Ep.:", style="CardLabel.TLabel").pack(side=tk.LEFT)
        ttk.Entry(
            row2,
            textvariable=self.episode_var,
            width=5,
            style="Dark.TEntry",
        ).pack(side=tk.LEFT, padx=(6, 16))

        ttk.Button(
            row2,
            text="Limpar",
            style="Secondary.TButton",
            command=self.on_clear,
        ).pack(side=tk.RIGHT)

        ttk.Label(
            search_card,
            textvariable=self.file_label_var,
            style="FileInfo.TLabel",
        ).pack(anchor=tk.W, pady=(8, 0))

        # Tabela de resultados
        table_card = ttk.Frame(container, style="Card.TFrame", padding=8)
        table_card.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        columns = ("release", "title", "ep", "lang", "format", "downloads", "rating", "match")
        self.tree = ttk.Treeview(
            table_card,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = {
            "release": ("Ficheiro / Release", 320, tk.W),
            "title": ("Série / Filme", 200, tk.W),
            "ep": ("Ep.", 68, tk.CENTER),
            "lang": ("Idioma", 120, tk.W),
            "format": ("Fmt", 52, tk.CENTER),
            "downloads": ("Downloads", 82, tk.E),
            "rating": ("Nota", 55, tk.CENTER),
            "match": ("Corresp.", 85, tk.CENTER),
        }

        for col, (label, width, anchor) in headings.items():
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor=anchor, stretch=(col in ("release", "title")))

        vsb = ttk.Scrollbar(table_card, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", lambda _e: self.on_download())

        # Barra de ações
        action_bar = ttk.Frame(container, style="Card.TFrame", padding=10)
        action_bar.pack(fill=tk.X)

        self.download_btn = ttk.Button(
            action_bar,
            text="Baixar Legenda",
            style="Primary.TButton",
            command=self.on_download,
        )
        self.download_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.preview_btn = ttk.Button(
            action_bar,
            text="Pré-visualizar",
            style="Secondary.TButton",
            command=self.on_preview,
        )
        self.preview_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.open_web_btn = ttk.Button(
            action_bar,
            text="Abrir no OpenSubtitles.org",
            style="Secondary.TButton",
            command=self.on_open_web,
        )
        self.open_web_btn.pack(side=tk.LEFT)

        self.progress = ttk.Progressbar(action_bar, mode="indeterminate", length=140)
        self.progress.pack(side=tk.RIGHT, padx=(10, 0))

        ttk.Label(
            action_bar,
            textvariable=self.status_var,
            style="Status.TLabel",
        ).pack(side=tk.RIGHT, padx=(10, 0))

    def _set_busy(self, busy: bool, status_text: str | None = None) -> None:
        self._busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        self.search_btn.configure(state=state)
        self.pick_btn.configure(state=state)
        self.download_btn.configure(state=state)
        self.preview_btn.configure(state=state)
        if status_text:
            self.status_var.set(status_text)
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    def on_pick_file(self) -> None:
        path_str = filedialog.askopenfilename(
            title="Selecionar ficheiro de vídeo",
            filetypes=VIDEO_FILETYPES,
        )
        if not path_str:
            return

        path = Path(path_str)
        self.selected_video_path = path
        cleaned = clean_query_text(path.stem)
        self.query_var.set(cleaned)

        season, episode = extract_season_episode(path.stem)
        self.season_var.set(str(season) if season is not None else "")
        self.episode_var.set(str(episode) if episode is not None else "")

        self.file_label_var.set(
            f"Ficheiro selecionado: {path.name} (pesquisa por hash exato + nome)"
        )
        self.on_search()

    def on_clear(self) -> None:
        self.selected_video_path = None
        self.query_var.set("")
        self.season_var.set("")
        self.episode_var.set("")
        self.file_label_var.set(
            "Nenhum ficheiro de vídeo selecionado (pesquisa por nome)"
        )
        self.results.clear()
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)
        self.status_var.set("Campos limpos.")

    def _parse_int_field(self, value: str, label: str) -> int | None:
        text = value.strip()
        if not text:
            return None
        try:
            num = int(text)
            if num < 0:
                raise ValueError
            return num
        except ValueError as exc:
            raise ValueError(f"{label} deve ser um número inteiro positivo.") from exc

    def on_search(self) -> None:
        if self._busy:
            return

        raw_query = self.query_var.get().strip()
        if not raw_query and not self.selected_video_path:
            messagebox.showwarning(
                "Pesquisa vazia",
                "Digite o nome da série/filme/ficheiro ou selecione um ficheiro de vídeo.",
            )
            return

        try:
            season = self._parse_int_field(self.season_var.get(), "Temporada")
            episode = self._parse_int_field(self.episode_var.get(), "Episódio")
        except ValueError as exc:
            messagebox.showwarning("Filtro inválido", str(exc))
            return

        # Se o utilizador alterou manualmente o texto para outro ficheiro, desvincula o vídeo anterior
        if self.selected_video_path:
            expected_stem = clean_query_text(self.selected_video_path.stem)
            if raw_query != expected_stem:
                self.selected_video_path = None
                self.file_label_var.set(
                    "Nenhum ficheiro de vídeo selecionado (pesquisa por nome)"
                )

        languages = LANGUAGE_PRESETS.get(self.language_var.get(), ["pob", "por"])
        video_path = self.selected_video_path

        self._set_busy(True, "A pesquisar no OpenSubtitles.org...")

        def worker() -> None:
            try:
                items = search_subtitles(
                    query=raw_query,
                    languages=languages,
                    file_path=video_path,
                    season=season,
                    episode=episode,
                )
                self.root.after(0, lambda: self._populate_results(items))
            except (OpenSubtitlesError, ValueError) as exc:
                self.root.after(0, lambda: self._on_error("Erro na pesquisa", str(exc)))
            except Exception as exc:
                self.root.after(
                    0,
                    lambda: self._on_error("Erro inesperado", str(exc)),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _populate_results(self, items: list[dict]) -> None:
        self.results = items
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        for idx, item in enumerate(items):
            release = item.get("SubFileName") or item.get("MovieReleaseName") or "-"
            title = item.get("MovieName") or "-"

            season = item.get("SeriesSeason")
            episode = item.get("SeriesEpisode")
            if season and episode and str(season) != "0":
                ep_str = f"S{int(season):02d}E{int(episode):02d}"
            else:
                ep_str = "-"

            lang = item.get("LanguageName") or item.get("SubLanguageID") or "-"
            fmt = (item.get("SubFormat") or "srt").upper()
            downloads = item.get("SubDownloadsCnt") or "0"
            rating = item.get("SubRating") or "-"
            matched_by = "Hash Exato" if item.get("MatchedBy") == "moviehash" else "Texto"

            self.tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(release, title, ep_str, lang, fmt, downloads, rating, matched_by),
            )

        count = len(items)
        self._set_busy(
            False,
            f"{count} legenda(s) encontrada(s)." if count else "Nenhuma legenda encontrada.",
        )

    def _get_selected_item(self) -> dict | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo(
                "Nenhuma seleção",
                "Selecione uma legenda na lista primeiro.",
            )
            return None
        idx = int(selection[0])
        if 0 <= idx < len(self.results):
            return self.results[idx]
        return None

    def on_download(self) -> None:
        if self._busy:
            return
        item = self._get_selected_item()
        if not item:
            return

        sub_link = item.get("SubDownloadLink")
        sub_ext = (item.get("SubFormat") or "srt").lower()
        sub_name = item.get("SubFileName") or f"legenda.{sub_ext}"

        if self.selected_video_path:
            default_dir = self.selected_video_path.parent
            default_name = f"{self.selected_video_path.stem}.{sub_ext}"
        else:
            default_dir = Path.home() / "Downloads"
            default_name = sub_name if sub_name.lower().endswith(f".{sub_ext}") else f"{sub_name}.{sub_ext}"

        dest_str = filedialog.asksaveasfilename(
            title="Guardar legenda como",
            initialdir=str(default_dir),
            initialfile=default_name,
            defaultextension=f".{sub_ext}",
            filetypes=[(f"Legenda ({sub_ext.upper()})", f"*.{sub_ext}"), ("Todos os Ficheiros", "*.*")],
        )
        if not dest_str:
            return

        self._set_busy(True, "A baixar legenda...")

        def worker() -> None:
            try:
                saved_path = download_subtitle(sub_link, dest_str)
                self.root.after(0, lambda: self._on_download_done(saved_path))
            except OpenSubtitlesError as exc:
                self.root.after(0, lambda: self._on_error("Erro no download", str(exc)))
            except Exception as exc:
                self.root.after(0, lambda: self._on_error("Erro inesperado", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_done(self, saved_path: Path) -> None:
        self._set_busy(False, f"Legenda guardada em: {saved_path}")
        messagebox.showinfo(
            "Download concluído",
            f"Legenda descarregada com sucesso:\n{saved_path}",
        )

    def on_preview(self) -> None:
        if self._busy:
            return
        item = self._get_selected_item()
        if not item:
            return

        sub_link = item.get("SubDownloadLink")
        sub_name = item.get("SubFileName") or "Legenda"
        self._set_busy(True, "A carregar pré-visualização...")

        def worker() -> None:
            try:
                snippet = preview_subtitle(sub_link, max_lines=60)
                self.root.after(0, lambda: self._show_preview_modal(sub_name, snippet))
            except OpenSubtitlesError as exc:
                self.root.after(0, lambda: self._on_error("Erro na pré-visualização", str(exc)))
            except Exception as exc:
                self.root.after(0, lambda: self._on_error("Erro inesperado", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _show_preview_modal(self, title: str, content: str) -> None:
        self._set_busy(False, "Pré-visualização carregada.")
        win = tk.Toplevel(self.root)
        win.title(f"Pré-visualização — {title}")
        win.geometry("680x440")
        win.configure(bg=BG_ROOT)

        frame = ttk.Frame(win, style="Root.TFrame", padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        text_widget = tk.Text(
            frame,
            wrap=tk.WORD,
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            insertbackground=TEXT_PRIMARY,
            font=("Consolas", 10),
            relief=tk.FLAT,
            padx=10,
            pady=10,
        )
        text_widget.insert("1.0", content)
        text_widget.configure(state=tk.DISABLED)
        text_widget.pack(fill=tk.BOTH, expand=True)

        ttk.Button(
            frame,
            text="Fechar",
            style="Secondary.TButton",
            command=win.destroy,
        ).pack(anchor=tk.E, pady=(10, 0))

    def on_open_web(self) -> None:
        item = self._get_selected_item()
        if not item:
            return
        url = item.get("SubtitlesLink")
        if url:
            webbrowser.open(url)
        else:
            messagebox.showinfo("Indisponível", "Link da página não disponível para este item.")

    def _on_error(self, title: str, message: str) -> None:
        self._set_busy(False, f"Erro: {message}")
        messagebox.showerror(title, message)


def main() -> None:
    root = tk.Tk()
    LocalizaLegendasApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
