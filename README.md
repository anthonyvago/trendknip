# TrendKnip

**Van trending video naar verticale clip met ondertitels, in één desktop-app voor macOS en Windows.**

TrendKnip houdt een feed met populaire YouTube-video's bij, zoekt de sterkste momenten in een video en maakt daar 9:16-clips met meelopende ondertitels van. Goedgekeurde clips plan je via Postiz in op je social kanalen. Alles gaat via de interface, je hebt geen terminal nodig.

> **Status: in aanbouw.** Er is nog geen release. Wat af is staat in [docs/VOORTGANG.md](docs/VOORTGANG.md), het ontwerp en het bouwplan in [SPECIFICATION.md](SPECIFICATION.md).

## Wat de app gaat doen

| Onderdeel | Wat je ermee doet |
|---|---|
| **Ontdekken** | Populaire video's bekijken per land, categorie of eigen onderwerp. De feed werkt zichzelf bij. |
| **Analyseren** | Een video aanklikken, je rechten bevestigen en de beste momenten laten zoeken, met score en uitleg per moment. |
| **Bewerken** | Clips inkorten, het kader aanpassen, ondertitels corrigeren en een stijl kiezen. |
| **Publiceren** | Clips als bestand opslaan of via Postiz als concept klaarzetten of inplannen. |
| **Aanpassen** | Thema's, kleuren, ondertitelstijlen, taal en updates beheren vanuit de instellingen. |

## Systeemeisen (gepland)

| | macOS | Windows |
|---|---|---|
| Versie | macOS 14 of nieuwer | Windows 11, of Windows 10 22H2 |
| Processor | Apple Silicon (M1 of nieuwer) | 64-bits Intel of AMD |
| Installer | `.dmg` | `-setup.exe`, zonder beheerdersrechten |

Macs met een Intel-processor worden in versie 1 niet ondersteund. De reden staat in [SPECIFICATION.md, hoofdstuk 4](SPECIFICATION.md#4-platforms-en-installers).

## Techniek

- **Interface:** TypeScript en React
- **Desktopschil:** Tauri 2
- **Verwerking:** Python 3.12 met FastAPI, FFmpeg, faster-whisper en ONNX Runtime
- **Opslag:** SQLite, lokaal op je computer
- **Publiceren:** Postiz, via de openbare API

## Privacy

- Video's en clips blijven op je computer, tot je zelf iets publiceert.
- API-sleutels staan in de sleutelhanger van macOS of Windows, niet in een leesbaar bestand.
- Kies je een AI-model in de cloud, dan gaat alleen de tekst van het transcript daarheen. Met Ollama blijft alles lokaal.
- De app verzamelt geen gebruiksgegevens.

## Rechten op video's

Gebruik alleen video's die van jou zijn of waarvoor je toestemming hebt. Een video in de feed zien betekent niet dat je hem mag downloaden, bewerken of opnieuw plaatsen. De importmodule met yt-dlp staat standaard uit, omdat downloaden botst met de voorwaarden van YouTube. Zet je hem aan, dan bevestig je per video welk recht je hebt. Weigert YouTube een download, dan kies je zelf een bestand. YouTube geeft kanalen die vooral clips van anderen herplaatsen bovendien minder bereik. De details vind je in [SPECIFICATION.md, hoofdstuk 3](SPECIFICATION.md#3-juridische-en-platformgrenzen).

## Meebouwen

1. Lees [CLAUDE.md](CLAUDE.md) en [SPECIFICATION.md](SPECIFICATION.md) helemaal, en begin bij hoofdstuk 14 (bouwplan).
2. Werk per fase in een eigen branch en open daarvoor een pull request.
3. Een fase is klaar als alle acceptatiecriteria zijn gehaald en de tests slagen.

### Ontwikkelen

Nodig: [uv](https://docs.astral.sh/uv/), Node 22 en FFmpeg met `libass` en `libx264`. uv haalt Python 3.12 zelf op.

```bash
cd backend
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy trendknip
uv run pytest -n auto
```

```bash
cd frontend
npm ci
npm run lint && npm run typecheck && npm test
npm run dev
```

Installers maken en een nieuwe versie uitbrengen staat in [docs/BOUWEN.md](docs/BOUWEN.md).

## Bouwt voort op

- [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip) (MIT): de basis voor transcriptie, highlights, kadrering en ondertitels
- [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip) (MIT): voorbeeld voor de verpakking met Tauri
- [Postiz](https://github.com/gitroomhq/postiz-app) (AGPL-3.0): publiceren, alleen via de API
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense): video's importeren, na het aanzetten van de importmodule
- [FFmpeg](https://ffmpeg.org), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) en de gezichtsmodellen van [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)

## Licentie

[MIT](LICENSE). Overgenomen code houdt zijn eigen copyrightvermelding. Alle licenties van derden staan in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
