# LocalizaLegendas

Aplicativo desktop em Python (`tkinter`) para pesquisar, pré-visualizar e baixar legendas diretamente do **OpenSubtitles.org** com base no nome da série/filme ou no ficheiro de vídeo.

## Funcionalidades

- **Pesquisa por nome ou release**: Digite o nome da série, filme ou nome completo do ficheiro (ex.: `Breaking Bad S01E01` ou `The.Last.of.Us.S01E01.1080p.WEB.H264`).
- **Seleção de ficheiro de vídeo**: Calcula automaticamente o hash OpenSubtitles de 64 bits para encontrar legendas com **sincronização exata** e sugere salvar o `.srt` na mesma pasta e com o mesmo nome do vídeo.
- **Filtros**: Seleção de idioma (`Português (BR + PT)`, `Português (Brasil)`, `Português (Portugal)`, `Inglês`, `Espanhol`, `Todos`), Temporada e Episódio.
- **Pré-visualização**: Veja as primeiras linhas da legenda antes de salvar.
- **Acesso direto**: Abra a página da legenda no `opensubtitles.org` com um clique.

## Como executar

- Dê um duplo clique em `Iniciar_LocalizaLegendas.bat`, ou execute no terminal:

```powershell
python app.py
```

## Requisitos

- Python 3.10+ (apenas biblioteca padrão; nenhuma instalação adicional é necessária).
