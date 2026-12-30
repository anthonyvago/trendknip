# TrendKnip

**Van trending video naar verticale clip met ondertitels, in één desktop-app voor macOS en Windows.**

TrendKnip houdt een feed met populaire YouTube-video's bij, zoekt de sterkste momenten in een video en maakt daar 9:16-clips met meelopende ondertitels van. Goedgekeurde clips plan je via Postiz in op je social kanalen. Alles gaat via de interface, je hebt geen terminal nodig.

> **Status: alle onderdelen zijn gebouwd, er is nog geen release.** De app is alleen op Linux getest, met nagebootste antwoorden van YouTube, Postiz en AI-diensten. Op macOS en Windows is nog geen enkele build getest. De installers zijn niet ondertekend, dus beide systemen waarschuwen of blokkeren bij de eerste start ([besluit B3](docs/BESLUITEN.md)).

| Document | Voor |
|---|---|
| [Handleiding](docs/HANDLEIDING.md) ([English](docs/HANDLEIDING.en.md)) | Installeren en gebruiken |
| [Privacybeleid](docs/PRIVACY.md) ([English](docs/PRIVACY.en.md)) | Wat er op je computer blijft en wat naar welke dienst gaat |
| [Voortgang](docs/VOORTGANG.md) | Wat af is, wat getest is en wat de eigenaar moet doen |
| [Testplan](docs/TESTPLAN.md) | De app nalopen op een echte Mac en Windows-pc |
| [Besluiten](docs/BESLUITEN.md) | Gemaakte keuzes en wat er vóór een openbare release moet gebeuren |
| [Bouwen](docs/BOUWEN.md) | Installers maken en een versie uitbrengen |
| [Kader](docs/KADER.md) | Hoe de app kiest wie er in beeld is, met metingen |
| [Specificatie](SPECIFICATION.md) | Ontwerp en bouwplan |

## Wat de app doet

| Onderdeel | Wat je ermee doet |
|---|---|
| **Ontdekken** | Populaire video's bekijken per land, categorie of eigen onderwerp. De feed werkt zichzelf bij. |
| **Analyseren** | Een video aanklikken, je rechten bevestigen en de beste momenten laten zoeken, met score en uitleg per moment. |
| **Bewerken** | Clips inkorten, het kader aanpassen, ondertitels corrigeren en een stijl kiezen. |
| **Publiceren** | Clips als bestand opslaan of via Postiz als concept klaarzetten of inplannen. |
| **Aanpassen** | Thema's, kleuren, ondertitelstijlen, taal en updates beheren vanuit de instellingen. |

## Systeemeisen

| | macOS | Windows |
|---|---|---|
| Versie | macOS 15 of nieuwer | Windows 11, of Windows 10 22H2 |
| Processor | Apple Silicon (M1 of nieuwer) | 64-bits Intel of AMD |
| Installer | `.dmg` | `-setup.exe`, zonder beheerdersrechten |

Macs met een Intel-processor worden in versie 1 niet ondersteund. De reden staat in [SPECIFICATION.md, hoofdstuk 4](SPECIFICATION.md#4-platforms-en-installers).

## Techniek

- **Interface:** TypeScript en React
- **Desktopschil:** Tauri 2
- **Verwerking:** Python 3.12 met FastAPI, FFmpeg, faster-whisper en MediaPipe
- **Opslag:** SQLite, lokaal op je computer
- **Publiceren:** Postiz, via de openbare API

## Privacy en rechten

- Je video's blijven op je computer, tot je zelf iets publiceert. Kies je een AI-dienst, dan gaat alleen de tekst van het transcript daarheen.
- Twee meegeleverde onderdelen sturen nog technische gebruiksgegevens naar Google en Microsoft. Zie het [privacybeleid](docs/PRIVACY.md#onderdelen-van-andere-makers).
- Gebruik alleen video's die van jou zijn of waarvoor je toestemming hebt. Ophalen van YouTube staat standaard uit, omdat het botst met de voorwaarden van YouTube. De details staan in [hoofdstuk 3](SPECIFICATION.md#3-juridische-en-platformgrenzen).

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

## Bouwt voort op

- [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip) (MIT): de basis voor transcriptie, highlights, kadrering en ondertitels
- [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip) (MIT): voorbeeld voor de verpakking met Tauri
- [Postiz](https://github.com/gitroomhq/postiz-app) (AGPL-3.0): publiceren, alleen via de API
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense): video's importeren, na het aanzetten van de importmodule
- [FFmpeg](https://ffmpeg.org), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) en [MediaPipe](https://pypi.org/project/mediapipe/)

## Licentie

[MIT](LICENSE). Overgenomen code houdt zijn eigen copyrightvermelding. Alle licenties van derden staan in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
