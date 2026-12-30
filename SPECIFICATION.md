# Specificatie TrendKnip

| | |
|---|---|
| Versie | 1.2, concept |
| Datum | 30 december 2026 |
| Status | Klaar om te bouwen vanaf fase 0. Besluit B1 is genomen: import met yt-dlp na de rechtenkeuze (hoofdstuk 15). |
| Doel van dit document | Een ontwikkelaar of AI-sessie kan hiermee zelfstandig verder bouwen. |

**Leeswijzer.** Feiten hebben een bronnummer, zoals [1]. De bronnen staan in hoofdstuk 17. `[inference]` is een eigen conclusie of ontwerpkeuze. `[unverified]` is niet aan een bron getoetst en moet je controleren voordat je erop bouwt. "Moet" is verplicht, "mag" is optioneel.

**Inhoud**

1. [Samenvatting en haalbaarheid](#1-samenvatting-en-haalbaarheid)
2. [Doel, gebruiker en afbakening](#2-doel-gebruiker-en-afbakening)
3. [Juridische en platformgrenzen](#3-juridische-en-platformgrenzen)
4. [Platforms en installers](#4-platforms-en-installers)
5. [Architectuur](#5-architectuur)
6. [Ontdekken: de trending-feed](#6-ontdekken-de-trending-feed)
7. [Importeren en analyseren](#7-importeren-en-analyseren)
8. [Clips bewerken en exporteren](#8-clips-bewerken-en-exporteren)
9. [Publiceren via Postiz](#9-publiceren-via-postiz)
10. [Interface en thema's](#10-interface-en-themas)
11. [Updates](#11-updates)
12. [Datamodel, API en instellingen](#12-datamodel-api-en-instellingen)
13. [Beveiliging, privacy en kwaliteit](#13-beveiliging-privacy-en-kwaliteit)
14. [Bouwplan](#14-bouwplan)
15. [Besluiten](#15-besluiten)
16. [Risico's](#16-risicos)
17. [Bronnen](#17-bronnen)

---

## 1. Samenvatting en haalbaarheid

TrendKnip is een desktop-app voor macOS en Windows. De gebruiker ziet een feed met populaire YouTube-video's, kiest een video, laat highlights zoeken, bewerkt verticale clips met ondertitels en plant ze in. Alles gaat via de interface.

**Conclusie: technisch haalbaar, met één harde beperking.** YouTube staat niet toe dat een app die zijn API gebruikt video's downloadt. De eigenaar koos op 30 december 2026 toch voor import met yt-dlp, na een verplichte rechtenkeuze per video (besluit B1). Het conflict met de voorwaarden blijft daarmee bestaan en is een bewust aanvaard risico.

| Onderdeel | Haalbaar? | Toelichting |
|---|---|---|
| Trending-feed die zichzelf bijwerkt | Ja, met beperking | Er is geen algemene trendinglijst meer. De officiële lijst bevat muziek, films en games [1]. Eigen onderwerpen vullen dat aan. |
| Highlights zoeken | Ja | Bestaande open code doet dit al, lokaal of met een AI-dienst [2]. |
| Verticale clips met ondertitels | Ja | Idem [2]. |
| Trending video importeren met yt-dlp | Technisch vaak, volgens de regels nee | YouTube weigert veel anonieme downloads [2]. Zie 3.1, 7.2 en besluit B1. |
| Publiceren via Postiz | Ja | TikTok-posts via een eigen, niet goedgekeurde app blijven privé [3]. |
| Eén app voor macOS en Windows | Ja | Een vergelijkbaar project levert al zo'n app [4]. |
| Installeren zonder waarschuwing | Alleen met betaalde of goedgekeurde ondertekening | Zie hoofdstuk 4. |

### 1.1 Bestaande alternatieven

`zhouxiaoka/autoclip` is al een desktop-app met installers voor Apple Silicon-Macs en Windows 10/11, verticale clips, ondertitels en een publicatiekalender [4]. De broncode bevat een Nederlandse vertaling. Een zoekactie in de broncode vond geen trending-feed en geen Postiz-koppeling.

| Optie | Voordeel | Nadeel |
|---|---|---|
| A. AutoClip Desktop gebruiken | Vandaag bruikbaar, niets bouwen | Geen trending-feed, geen Postiz, minder aanpasbaar |
| B. AutoClip Desktop forken | Veel functies meteen aanwezig | Ongeveer 387.000 regels code, eigen releaseproces, telemetrie die je moet verwijderen |
| **C. Eigen app op een kleine basis (gekozen)** | Overzichtelijk, volledig aanpasbaar, precies de gewenste flow | Meer eigen bouwwerk |

**Besluit: C** `[inference]`. De verwerking komt uit `artbyjazi/autoclip`: ongeveer 16.000 regels Python, TypeScript en CSS, onder de MIT-licentie. De aanpak voor installers komt uit `zhouxiaoka/autoclip`, ook MIT. **Aanbeveling:** probeer AutoClip Desktop een uur uit vóór fase 1. Is dat goed genoeg, dan is bouwen niet nodig.

---

## 2. Doel, gebruiker en afbakening

**Gebruiker.** Eén persoon op een eigen computer, zonder technische kennis. Er is geen server, geen account en geen teamfunctie.

**Hoofdflow**

1. De gebruiker opent de app en ziet nieuwe video's in de feed.
2. De gebruiker klikt een video aan en ziet de speler, de cijfers en de licentie.
3. De gebruiker geeft aan welk recht hij op de video heeft. De app haalt de video op. Lukt dat niet, dan kiest de gebruiker zelf een bestand.
4. De app transcribeert, zoekt highlights en toont een ranglijst.
5. De gebruiker past clips aan en keurt ze goed.
6. De app exporteert de clips of zet ze in Postiz.

**Niet in versie 1**

- Mobiele apps, een webversie en samenwerken met meerdere gebruikers
- Synchroniseren tussen computers. "Synchroniseren" betekent hier dat de feed zichzelf bijwerkt.
- Volledig automatisch publiceren zonder goedkeuring
- Een volledige tijdlijneditor, AI-stemmen en gegenereerde video
- Het omzeilen van DRM, betaalmuren of toegangsbeperkingen. Dit komt ook later niet.

---

## 3. Juridische en platformgrenzen

Dit is een technische vertaling van de voorwaarden, geen juridisch advies.

### 3.1 Regels van YouTube

| Regel | Gevolg voor TrendKnip |
|---|---|
| Downloaden, reproduceren of wijzigen mag alleen als de dienst dat uitdrukkelijk toestaat, of met voorafgaande schriftelijke toestemming van YouTube en, waar van toepassing, de rechthebbende [5]. | De importmodule wijkt hiervan af (B1). Hij staat standaard uit en vraagt een rechtenkeuze per video. |
| Een API-client mag geen kopieën van YouTube-video's downloaden, opslaan of cachen zonder voorafgaande schriftelijke goedkeuring [6]. | De feed en de import raken elkaar hier. Scheiding in de code lost dit conflict niet op `[inference]`. |
| Scrapen mag niet, en gescrapete YouTube-gegevens gebruiken ook niet [6]. | De feed gebruikt alleen de officiële API. Transcripts en "meest bekeken"-grafieken worden niet gescrapet. |
| API-gegevens mag je niet langer dan 30 dagen bewaren zonder ze te vernieuwen [6]. | De cache vernieuwt of verwijdert records binnen 30 dagen. |
| Nieuwe of afgeleide statistieken maken uit API-gegevens mag niet. Zelf berekende cijfers vragen in elk geval een duidelijke vermelding dat ze niet van YouTube komen [6]. | **Geen score zoals "views per uur" in versie 1.** Sorteren gebeurt met de sortering van YouTube zelf. |
| Het moet duidelijk zijn dat YouTube de bron is, volgens de huisstijlregels [6]. | Bronvermelding op elke kaart en detailpagina. |
| Gebruikers moeten akkoord gaan met een privacybeleid. Dat verwijst naar het beleid van Google, en de app verwijst naar de voorwaarden van YouTube [6]. | Onderdeel van de eerste start. |
| Eén API-project per client. Je mag API-sleutels niet delen of in een open-sourceproject opnemen [6]. | Nooit een sleutel in de repo. De gebruiker voert een eigen sleutel in. Of dat past bij "één project per client" is onduidelijk. Vraag dit na bij YouTube vóór een openbare release. |

### 3.2 Hergebruik van clips van anderen

- YouTube kondigde op 1 oktober 2026 aan dat kanalen die vooral video's van anderen herplaatsen, zonder wezenlijke verandering, minder bereik krijgen in Shorts [7].
- Hergebruikte video's kunnen inkomsten kosten voor het hele kanaal. Bewerkingen met een duidelijk eigen inbreng, zoals een kritische bespreking, mogen wel [8].
- Meta neemt vergelijkbare maatregelen op Facebook [9].

**Ontwerpgevolg:** de app stimuleert eigen inbreng. Bij materiaal van anderen toont het publicatiescherm de vraag "Wat voeg je zelf toe?" en een veld voor bronvermelding.

### 3.3 Rechtenkeuze per video

Zonder rechtenkeuze start geen analyse. De keuze wordt met datum bij de bron opgeslagen.

| Keuze | Vereist | Bronvermelding in de post |
|---|---|---|
| Eigen video | Bevestiging | Niet nodig |
| Toestemming van de maker | Notitie of bestand als bewijs | Volgens afspraak |
| Creative Commons | Licentie van de video is `creativeCommon` | Automatisch ingevuld en verplicht |
| Geen of onbekend | n.v.t. | Analyse geblokkeerd, met uitleg |

Een Creative Commons-licentie regelt het hergebruik van de video. Ze geeft geen toestemming om via elke methode te downloaden `[inference]`.

### 3.4 Softwarelicenties

| Component | Licentie | Afspraak |
|---|---|---|
| `artbyjazi/autoclip`, `zhouxiaoka/autoclip` | MIT | Copyrightvermelding behouden in `THIRD_PARTY_NOTICES.md` |
| Postiz | AGPL-3.0 [10] | Alleen via de API. Geen broncode overnemen. |
| yt-dlp | Unlicense. De kant-en-klare PyInstaller-bestanden zijn GPLv3+ [11]. | Alleen het Python-pakket gebruiken |
| FFmpeg met libx264 | GPL `[unverified]` | Als los programma aanroepen, licentietekst en verwijzing naar de broncode meeleveren |
| Lettertypen Anton en Inter | SIL Open Font License [2] | Licentiebestand meeleveren |

---

## 4. Platforms en installers

### 4.1 Ondersteunde systemen

| Systeem | Versie 1 | Reden |
|---|---|---|
| macOS op Apple Silicon | Ja, vanaf macOS 15 `[inference]` | MediaPipe werkt vanaf macOS 11.0 [12], maar de vastgezette versies van opencv, onnxruntime en av in `backend/uv.lock` zijn gemaakt voor macOS 14 en 15. De installer zelf controleert nu nog op macOS 13. |
| macOS op Intel | Nee | MediaPipe 1.5.0 heeft geen versie voor Intel-Macs [12] |
| Windows 11, x64 | Ja | |
| Windows 10 22H2, x64 | Ja | WebView2 zit in Windows 10 vanaf de update van april 2018 [13] |
| Windows op ARM | Nee, later onderzoeken | MediaPipe is er wel voor [12], de rest van de keten is niet nagekeken |

Windows 10 krijgt sinds 14 oktober 2025 geen gewone ondersteuning meer. Consumenten die zich aanmelden, krijgen beveiligingsupdates tot 12 oktober 2027 [14]. **Heroverweeg Windows 10-ondersteuning op die datum.**

### 4.2 Verpakking

| | macOS | Windows |
|---|---|---|
| Bestand | `TrendKnip_<versie>_aarch64.dmg` | `TrendKnip_<versie>_x64-setup.exe` (NSIS) |
| Rechten | Slepen naar Programma's | Installatie per gebruiker, zonder beheerder [13] |
| WebView | WKWebView van macOS | WebView2, `downloadBootstrapper` |
| Gebruikersdata | `~/Library/Application Support/TrendKnip` | `%APPDATA%\TrendKnip` |

**Python wordt meegeleverd met `python-build-standalone`, niet met PyInstaller.** `zhouxiaoka/autoclip` meldt dat zijn PyInstaller-workflows nooit een werkende, installeerbare app opleverden. Met een meegeleverde Python plus statische FFmpeg lukte dat wel [4].

**Regels voor de build**

- Alle downloads hebben een vaste versie en een SHA-256-controle. Bij een afwijking stopt de build.
- FFmpeg en ffprobe zijn statische builds met `libass` en `libx264`. Kandidaten zijn `ffmpeg.martin-riedl.de` voor macOS arm64 en de builds van Gyan voor Windows [4]. De build test beide filters.
- De installer stopt eerst de achtergrondprocessen. Daarna verwijdert hij de oude mappen `backend` en `site-packages`. Zonder die stap blijven oude bestanden achter en ontstaan versieconflicten [4].
- Er is een bekende melding dat Tauri met NSIS een oud sidecar-bestand kan behouden bij een update [15]. Test daarom altijd een update over een bestaande installatie.
- Spraakmodellen zitten niet in de installer. De app downloadt ze bij de eerste start.

### 4.3 Ondertekening

| Platform | Zonder ondertekening | Met ondertekening |
|---|---|---|
| macOS | macOS blokkeert de app. De gebruiker moet naar Systeeminstellingen, Privacy en beveiliging, Open toch [16]. | Developer ID plus notarisatie. Vereist het Apple Developer Program, $99 per jaar [17]. |
| Windows | SmartScreen waarschuwt. De gebruiker kiest Meer informatie, Toch uitvoeren [4]. Op Windows 11 kan Smart App Control de app helemaal blokkeren, zie hieronder. | Zie hieronder |

**Smart App Control.** Dit onderdeel van Windows 11 blokkeert bestanden zonder handtekening, tenzij ze een goede reputatie hebben [37]. De gebruiker kan geen uitzondering maken voor één app. Hij kan Smart App Control alleen helemaal uitzetten, en weer aanzetten lukt niet op elke pc [38]. Op zo'n pc werkt "Toch uitvoeren" dus niet `[inference]`. De handleiding legt dit uit.

**Opties voor Windows**

| Optie | Kosten | Geschikt? |
|---|---|---|
| Azure Artifact Signing | Vanaf $9,99 per maand | Particulieren alleen in de VS en Canada, organisaties ook in de EU. Nieuwe bestanden geven nog steeds waarschuwingen tot er reputatie is [18]. |
| SignPath Foundation | Gratis voor open source | Aanvraag nodig. `zhouxiaoka/autoclip` wacht hier zelf nog op [4]. |
| Microsoft Store (MSIX) | Gratis | Geen waarschuwingen, wel een ander pakketformaat [18] |

**Voorstel** `[inference]`: bouw en test eerst zonder ondertekening, want voor eigen gebruik is dat genoeg. Regel Apple-ondertekening zodra anderen de app gebruiken. De updatehandtekening van Tauri (hoofdstuk 11) is wel vanaf de eerste release verplicht. Die staat los van de ondertekening voor macOS en Windows.

### 4.4 Bouwen met GitHub Actions

Een macOS-app bouw je op een Mac en een Windows-installer op Windows. Een cloudsessie draait op Linux [19] en kan de eindproducten dus niet testen. Daarom bouwt GitHub Actions ze.

| Taak | Runner |
|---|---|
| Lint, tests, frontend-build | `ubuntu-latest` |
| macOS-installer | `macos-15` |
| Windows-installer | `windows-latest` |

Standaard-runners zijn gratis voor openbare repo's. In een privérepo kost macOS $0,062 en Windows $0,010 per minuut na het tegoed [20]. Bouw installers in een privérepo daarom alleen handmatig of bij een versietag.

---

## 5. Architectuur

### 5.1 Overzicht

```
┌──────────────────────────── TrendKnip.app / TrendKnip.exe ────────────────────────────┐
│                                                                                       │
│  Tauri 2 (Rust)                         React + TypeScript (in de WebView)            │
│  · venster, menu, systeemvak            · Ontdekken, Projecten, Bewerken,             │
│  · start en stopt de backend              Publiceren, Instellingen                    │
│  · app-updates                                         │                              │
│         │ start, geeft sessietoken                     │ HTTP + SSE op 127.0.0.1      │
│         ▼                                              ▼                              │
│  ┌──────────────────────── Python 3.12, FastAPI ───────────────────────────────┐      │
│  │ discover/    feed, onderwerpen, quotum     → YouTube Data API               │      │
│  │ importers/   bestand, (optioneel) yt-dlp                                    │      │
│  │ pipeline/    prepare → transcribe → highlights → reframe → captions → export│      │
│  │ publish/     Postiz-client                 → Postiz (cloud of zelf gehost)  │      │
│  │ jobs/        wachtrij, voortgang, herstel                                   │      │
│  │ updates/     onderdelen en modellen                                         │      │
│  └──────────────┬──────────────────────────────┬───────────────────────────────┘      │
│                 ▼                              ▼                                      │
│        SQLite + mediamap              FFmpeg / ffprobe (los programma)                │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Technische keuzes

| Keuze | Gekozen | Afgewezen, en waarom `[inference]` |
|---|---|---|
| Desktopschil | Tauri 2 | Electron levert een eigen browser mee en is groter. pywebview heeft geen ingebouwde updater. |
| Interface | React 18, TypeScript, Vite, Tailwind 4 | Sluit aan op de basiscode |
| Backend | Python 3.12, FastAPI | De AI- en videobibliotheken zijn er in Python. Rust zou alles opnieuw vragen. |
| Database | SQLite in WAL-modus | Een databaseserver is onnodig voor één gebruiker |
| Transcriptie | faster-whisper | Zie 7.3 voor snelheid op de Mac |
| Kadrering | MediaPipe FaceLandmarker en de beeldwisselherkenning van FFmpeg | MediaPipe zit in de basiscode. PySceneDetect vond bij onze tests geen beeldwissels, en FFmpeg geeft het exacte tijdstip |
| Voortgang | Server-Sent Events | WebSockets zijn hier niet nodig |

Python blijft op 3.12, omdat de basiscode `>=3.11,<3.13` eist [2].

### 5.3 Hergebruik uit `artbyjazi/autoclip`

Vastgezet op commit `5d0eac36fa615b79dd2104083bf273a96f8d68bb`. Kopieer de code naar de eigen repo en vermeld de herkomst.

| Bestaande module | Actie |
|---|---|
| `pipeline/` (transcribe, highlights, boundaries, captions, export, reframe, runner) | Overnemen |
| `providers/` (Anthropic, OpenAI-compatibel, Gemini, Ollama) | Overnemen, modelnamen niet vastleggen in code |
| `jobs/`, `db/`, `config.py`, `paths.py` | Overnemen en uitbreiden, `paths.py` met de mappen uit 4.2 |
| `pipeline/ingest.py` | Splitsen: bestandsimport overnemen, YouTube-deel naar de optionele module uit 7.2 |
| `frontend/` | `ClipPlayer`, `TrimBar` en `CaptionEditor` als basis, de rest nieuw ontwerpen |
| `cli.py` | Niet overgenomen. Ontwikkeling en tests gebruiken de API en `PipelineRunner` rechtstreeks. |
| Sprekerherkenning met WhisperX | Niet overgenomen in versie 1. Dit vraagt PyTorch en een los account. |

**Behoud deze ontwerpkeuzes uit de basiscode** [2]:

- Het AI-model geeft woordnummers terug, geen tijden. De app zoekt de tijden zelf op.
- Elke stap schrijft zijn resultaat weg. Een herstart gaat verder bij de stap die mislukte.
- Het kader springt bij een nieuwe scène en schuift niet door een montageovergang heen.
- De app draait één video tegelijk.

**Nog te toetsen.** De basiscode noemt zichzelf pre-1.0 en heeft de kwaliteit van de kadrering niet op een vaste testset getoetst [2]. De code is voor deze specificatie gelezen, niet uitgevoerd. De kadrering is in fase 2 vervangen en wordt gemeten met een vaste testset, zie [docs/KADER.md](docs/KADER.md).

### 5.4 Mapindeling

```
trendknip/
├── README.md  SPECIFICATION.md  CLAUDE.md  LICENSE  THIRD_PARTY_NOTICES.md
├── backend/
│   ├── pyproject.toml
│   ├── trendknip/{api,discover,importers,pipeline,providers,publish,jobs,db,updates}/
│   └── tests/
├── frontend/
│   └── src/{app,pages,components,features,themes,i18n,api}/
├── src-tauri/                 # Rust-schil, installerconfiguratie, iconen
├── scripts/                   # build_macos.sh, build_windows.sh, pins.env, checks
├── docs/                      # beslissingen, privacybeleid, handleiding
└── .github/workflows/         # ci.yml, desktop.yml
```

---

## 6. Ontdekken: de trending-feed

### 6.1 Bronnen

| Bron | API-aanroep | Levert | Kosten [21] |
|---|---|---|---|
| **Populair** | `videos.list`, `chart=mostPopular`, met `regionCode` en `videoCategoryId` [22] | Trending muziek, films en games [1], hooguit 4 pagina's van 50 | 1 eenheid per pagina |
| **Onderwerpen** | `search.list`, met `type=video`, `q`, `order=viewCount`, `publishedAfter` (7 dagen terug), `regionCode` en `relevanceLanguage` [28] | De 50 meest bekeken recente video's over een eigen onderwerp | 1 van 100 zoekacties per dag |
| **Kanalen** | `channels.list` (`id`, `forHandle` of `forUsername`) en `playlistItems.list` van de lijst met uploads [29] | De laatste 50 video's van gekozen kanalen, ook het eigen kanaal | 1 eenheid per aanroep |
| **Details** | `videos.list` met maximaal 50 ID's [22] | Duur, statistieken en licentie | 1 eenheid |
| **Landen** | `i18nRegions.list` | Landen om uit te kiezen. Zonder sleutel gebruikt de app een eigen lijst `[unverified]` | 1 eenheid |
| **Categorieën** | `videoCategories.list` met `regionCode` [30] | Namen voor het filter. Ook gebruikt om de sleutel te testen | 1 eenheid |

De overige aanroepen delen 10.000 eenheden per dag. Het quotum begint opnieuw om middernacht Pacific Time. Elke volgende pagina en ook een ongeldige aanroep kost minstens 1 eenheid [21]. Alle lijsten geven maximaal 50 resultaten per pagina [31].

- De sleutel gaat mee in de header `x-goog-api-key`. Google raadt dat aan, omdat een sleutel in het adres kan uitlekken [32].
- Een regio of categorie zonder lijst geeft fout `videoChartNotFound` [33]. De app toont dat bij die bron.
- Een oud adres van de vorm `youtube.com/c/naam` is niet op te zoeken via de API. De app vraagt dan om de naam met `@`.
- Bij het eerste gebruik staat er één bron klaar: **Populair**, voor het land uit de instellingen.

### 6.2 Quotumplanning

Er zijn 100 zoekacties per dag [21]. Reserveer er 20 voor handmatig verversen. Dan blijven er 80 over voor automatische synchronisatie.

| Interval | Keer per dag | Maximaal aantal onderwerpen |
|---|---|---|
| 2 uur | 12 | 6 |
| **3 uur (standaard)** | **8** | **10** |
| 4 uur | 6 | 13 |
| 6 uur | 4 | 20 |

De instellingen tonen dit maximum. De app weigert een combinatie die het quotum overschrijdt en stelt een langer interval voor. Passen de onderwerpen toch niet bij het interval, dan werkt de app ze minder vaak bij.

De app telt elke aanroep vóór het versturen, omdat Google ook mislukte aanroepen rekent [21]. Alleen als er geen verbinding met Google tot stand kwam, vervalt de telling. Automatisch bijwerken stopt bij 80 zoekacties per dag, ook als er handmatig niets is gebruikt.

Is het quotum op, dan probeert de app die bron weer zodra het quotum opnieuw begint. De melding verdwijnt dan vanzelf. De dag komt van de klok van de computer. Staat de datum verkeerd, dan telt de app te vroeg opnieuw. Google houdt zelf ook een telling bij en weigert dan, wat de app behandelt als een gewone dag waarop het quotum op is.

### 6.3 Synchronisatie

- De app werkt de feed bij tijdens gebruik, bij het openen als de laatste keer te lang geleden is, en via de knop "Nu bijwerken".
- Met "Actief blijven in de achtergrond" werkt de feed ook bij als het venster dicht is. Dit staat standaard uit.
- Nieuwe video's krijgen het label "Nieuw" tot de gebruiker ze heeft gezien. De lijst verspringt niet tijdens het lezen: een balk toont "12 nieuwe video's".
- Elke bron onthoudt wanneer hij voor het laatst is geprobeerd. Na de slaapstand of een verzette klok volgt daarom één synchronisatie en geen reeks. Zonder internet probeert de app het na 5 minuten opnieuw.
- Eén synchronisatie tegelijk. Een bron die mislukt, houdt de andere niet tegen.
- Een lijst hoort bij de vraag waarop hij het antwoord was. Bij een andere zoekterm, categorie of een ander land begint de lijst van die bron daarom leeg.
- Stopt de backend onverwacht, dan start de app hem hooguit twee keer opnieuw, na 2 en 10 seconden. Draait hij 5 minuten goed, dan telt dat weer vanaf nul. Lukt het niet, dan toont het venster een melding. Staat het venster uit, dan krijgt het pictogram in het systeemvak een rode stip en een regel in het menu.
- Na 30 dagen wordt een record vernieuwd of verwijderd. Bewaarde en verborgen video's vernieuwt de app na 20 dagen, ook als alle bronnen op pauze staan. Verlopen gegevens komen nooit in beeld, ook niet als de app weken dicht was. De keuzes van de gebruiker (bewaard, verborgen, gezien) blijven. Dezelfde regel geldt voor namen van kanalen. Bestaande projecten houden alleen de titel, de link, de rechtenkeuze en de bronvermelding die de gebruiker heeft opgeslagen. Laat toetsen of dat binnen de opslagregels valt `[inference]`.
- Bij een netwerkfout blijft de laatste feed zichtbaar, met het tijdstip van de laatste geslaagde synchronisatie.

### 6.4 Filters en acties

- **Volgorde:** die van YouTube, zonder eigen score. Meerdere bronnen worden om en om samengevoegd: eerst de nummer 1 van elke bron, dan alle nummers 2, met **Populair** voorop. Staat een video in meer lijsten, dan telt de beste plaats. Alles komt van YouTube, want zoekresultaten mogen niet gemengd worden met die van anderen [6].
- **Filters:** bron, land, categorie, periode, minimale duur, taal en licentie ("Alleen Creative Commons")
- **Standaard verborgen:** livestreams, geplande uitzendingen en video's korter dan 3 minuten `[inference]`
- **Acties:** openen, bewaren, verbergen, "Kanaal volgen" en "Kanaal verbergen"
- **Kaart:** miniatuur, titel, kanaal, duur, aantal weergaven, datum, licentie en YouTube-vermelding

### 6.5 Detailpagina

De speler staat op een kleine pagina van de lokale server. YouTube weigert het afspelen met fout 153 als de pagina zich niet bekendmaakt met de header `Referer` [34], en een pagina van de app zelf (`tauri://`) stuurt die niet mee `[inference]`. De lokale pagina stuurt alleen `http://127.0.0.1:<poort>` en het app-ID mee. Een test op 30 december 2026 gaf zonder `Referer` fout 153 en met dit adres een afspeelbare video. De speler is minstens 200 bij 200 pixels, krijgt niets over zich heen en start niet vanzelf [34]. De app gebruikt `youtube-nocookie.com`, zodat kijken geen invloed heeft op aanbevelingen [35]. Links in de speler openen in de gewone browser, alleen naar `https://www.youtube.com`.

De detailpagina toont de officiële ingesloten speler, de cijfers van YouTube, de licentie en de rechtenkeuze. De knop **Highlights zoeken** wordt actief zodra de rechtenkeuze is gemaakt. Eén klik haalt dan de video op en start de analyse. Staat de importmodule uit, dan vraagt de knop om een bestand.

### 6.6 API-sleutel instellen

Een stap-voor-stapscherm in de app legt uit hoe je een sleutel maakt in Google Cloud, met een knop die de juiste pagina opent. De knop "Sleutel testen" doet één goedkope aanroep en geeft een begrijpelijke melding. Zonder sleutel werken bestandsimport, bewerken en exporteren gewoon.

---

## 7. Importeren en analyseren

### 7.1 Bronnen voor video

Alle bronnen volgen dezelfde interface. Zo kan de YouTube-import uitvallen of verdwijnen zonder dat de rest van de app stopt.

```python
class SourceImporter(Protocol):
    id: str
    def can_handle(self, request: ImportRequest) -> bool: ...
    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source: ...
```

| Importer | Versie 1 | Beschrijving |
|---|---|---|
| `local_file` | Ja | Slepen of kiezen: mp4, mov, mkv, webm, m4v, mp3, wav, m4a |
| `linked_file` | Ja | Een bestand koppelen aan een video uit de feed, zodat titel en bronvermelding meekomen |
| `youtube_ytdlp` | Ja, vanaf fase 4 | Zie 7.2 |

### 7.2 Importmodule `youtube_ytdlp`

Gekozen in besluit B1. De module botst met de voorwaarden uit 3.1. De app legt dat uit en presenteert de module nooit als goedgekeurd door YouTube.

**Aanzetten**

- De module staat standaard uit. De gebruiker zet hem één keer aan, na een korte uitleg over de voorwaarden en het risico voor zijn API-toegang.
- Daarna geldt per video de rechtenkeuze uit 3.3. Alleen "Eigen video", "Toestemming" en "Creative Commons" geven toegang. De backend dwingt dit af.
- "Creative Commons" is alleen te kiezen als de API die licentie voor de video meldt.

**Verloop**

1. De gebruiker klikt op **Highlights zoeken** en maakt de rechtenkeuze.
2. De app toont duur, geschatte grootte en vrije schijfruimte. Boven 3 uur of 5 GB vraagt hij om bevestiging `[inference]`.
3. De download loopt als eigen stap in de wachtrij, met voortgang en een annuleerknop.
4. De app controleert het bestand met ffprobe en start de analyse.

**Techniek**

- Gebruik `yt-dlp[default]` als Python-pakket, met `yt-dlp-ejs`. Lever Deno mee, versie 2.3.0 of nieuwer [23], met een vaste versie en hashcontrole. Het onderdeel `mutagen` blijft weg: het is GPL en alleen nodig voor miniaturen in audiobestanden.
- Beeldkwaliteit: maximaal 1080p, gemeten aan de korte kant, dus ook bij staande video's. Samengevoegd tot mp4. Alleen losse video's, geen playlists.
- Eén download tegelijk, alleen na een klik van de gebruiker. De feed downloadt nooit op de achtergrond.
- Bronbestanden worden standaard 14 dagen na het laatste gebruik verwijderd: een export, een analyse, of het opnieuw kiezen of ophalen van het bestand. Dit is instelbaar. Zonder export blijft het bestand staan.
- De module werkt los bij van de app (hoofdstuk 11).

**Als YouTube weigert**

De basiscode meldt dat YouTube in 2026 de meeste anonieme downloads met een botcontrole blokkeert [2]. Reken er dus op dat dit regelmatig gebeurt.

- De app omzeilt geen botcontroles, inlogmuren, DRM of andere beveiliging. Neem de instelling `cookies_from_browser` uit de basiscode daarom niet over.
- yt-dlp vraagt een video standaard op als meerdere soorten YouTube-spelers en probeert er meer bij een inlogmuur of leeftijdscontrole. De app staat één soort speler toe en stopt bij de eerste weigering, ook als die al op de webpagina staat. Daardoor lukken minder video's dan met yt-dlp zelf.
- yt-dlp bevestigt standaard zelf leeftijds- en inhoudswaarschuwingen en de cookievraag. De app laat dat weg. Video's met zo'n waarschuwing zijn dus niet op te halen.
- Een nieuwe versie van yt-dlp wordt pas gebruikt als de zelftest bewijst dat deze regels ook daarin werken.
- Bij een weigering stopt de app na één poging. Hij toont de reden en biedt **Bestand kiezen** aan. De rechtenkeuze en de gegevens van de video blijven staan.
- Privévideo's, video's voor leden en verwijderde video's geven elk een eigen melding.

### 7.3 Transcriptie

| | Versie 1 | Later |
|---|---|---|
| Windows met NVIDIA | faster-whisper op de videokaart | |
| Windows zonder NVIDIA | faster-whisper op de processor | |
| Apple Silicon | faster-whisper op de processor | whisper.cpp met Metal |

Op een Mac gebruikt faster-whisper alleen de processor, terwijl whisper.cpp de grafische chip benut [24]. Bouw daarom een `TranscriptionEngine`-interface, zodat een tweede engine er later bij kan. Eis aan elke engine: betrouwbare tijden per woord, want de ondertitels hangen daarvan af.

Standaardmodel is `small`. De app raadt een model aan op basis van de computer en toont de downloadgrootte vooraf. Een `.srt`-bestand meeleveren mag ook. Dat slaat de transcriptie over, met minder nauwkeurige woordtijden.

### 7.4 Highlights

| Methode | Kosten | Kwaliteit `[inference]` | Data naar buiten |
|---|---|---|---|
| AI-dienst met eigen sleutel | Per gebruik | Hoogst | Alleen transcripttekst |
| Ollama, lokaal | Gratis | Afhankelijk van het model | Niets |
| Snelle selectie zonder AI | Gratis | Laagst, wel direct bruikbaar | Niets |

- **AI-modellen:** de app haalt de lijst met modellen op bij de aanbieder. Leg geen modelnamen vast in de code.
- **Ollama:** de app herkent of Ollama draait en kan een model downloaden met een knop.
- **Snelle selectie:** kies blokken van hele zinnen op basis van lengte, spreektempo, vragen, getallen en stiltes. Label het resultaat duidelijk als "Zonder AI".
- **Uitvoer per clip:** begin- en eindwoord, titel, openingszin, score van 0 tot 100 en een reden in één zin.
- **Standaardinstellingen:** 20 tot 90 seconden, maximaal 10 clips.
- **Prompt:** de tekst staat in een los bestand met versienummer. De gebruiker kan extra aanwijzingen geven, zoals "zoek vooral grappige momenten".
- **Transcripttekst is onbetrouwbare invoer.** Opdrachten in een transcript worden nooit uitgevoerd. De app accepteert alleen JSON die aan het schema voldoet.

### 7.5 Voortgang en fouten

Stappen: voorbereiden, transcriberen, highlights, kadreren, ondertitelen, klaar. Elke stap toont de voortgang. Annuleren en hervatten kan altijd. Elke foutmelding zegt wat er misging en wat de gebruiker kan doen.

---

## 8. Clips bewerken en exporteren

### 8.1 Editor

- Ranglijst met score, titel, duur en status (nieuw, goedgekeurd, afgewezen, geëxporteerd)
- Speler in 9:16 met een live voorbeeld van kader en ondertitels
- Inkorten op woordniveau via het transcript, of met grepen op de tijdlijn
- Kader: automatisch, vast midden, handmatig verschuiven, of passend met wazige achtergrond
- Ondertitels: tekst corrigeren per woord, stijl en positie kiezen
- Ongedaan maken en opnieuw, met automatisch opslaan

### 8.2 Ondertitelstijlen

De vier basisstijlen uit de basiscode zijn het vertrekpunt. De gebruiker kan ze dupliceren en aanpassen: lettertype, grootte, kleuren, omlijning, achtergrondvak, hoofdletters, positie, woorden per regel en animatie. Stijlen zijn te exporteren en importeren als `.trendknip-style`, een JSON-bestand.

De eigen stijlen staan als JSON-bestanden in de map `styles` van de datamap. Bij opslaan en importeren controleert de backend elk veld: alleen bekende velden met geldige waarden, en hooguit 64 kB. Klopt er iets niet, dan voegt de app niets toe en toont hij een lijst met wat er mis is. Een import vervangt nooit een bestaande stijl. Clips met een verwijderde stijl krijgen de standaardstijl.

Het voorbeeld in de app en de export moeten overeenkomen. Een test vergelijkt daarom beelden uit beide.

### 8.3 Export

| Instelling | Standaard |
|---|---|
| Formaat | 1080 × 1920, H.264, AAC, mp4 |
| Geluidsniveau | −14 LUFS |
| Codering | Hardware als een echte proefcodering slaagt, anders `libx264` |
| Extra | Optioneel `.srt` |
| Bestandsnaam | Instelbaar patroon, veilig voor macOS en Windows |
| Map | Zelf te kiezen, met de knop "Toon in Finder" of "Toon in Verkenner" |

Ook 1:1 en 16:9 zijn mogelijk.

---

## 9. Publiceren via Postiz

Nagekeken op 30 december 2026 in de documentatie [25] en in de broncode van Postiz, commit `ac644b1` [10]. Er is niets met een echt Postiz-account getest.

### 9.1 Koppeling

De gebruiker kiest Postiz Cloud of een eigen server en plakt een API-sleutel. De app test de koppeling en toont de kanalen.

| | Waarde |
|---|---|
| Basisadres cloud | `https://api.postiz.com/public/v1` [25] |
| Basisadres zelf gehost | `https://<server>/api/public/v1` [25]. Met een eigen adres voor de backend: `https://<backend>/public/v1` [10]. De Postiz-node voor n8n vraagt om het deel tot en met `/api` [26]. De app zoekt het juiste adres zelf op. |
| Versleuteling | `https` is verplicht. Alleen op de eigen computer en in het thuisnetwerk mag `http`, en dan nooit via een proxy: die zou de sleutel kunnen lezen. IP-adressen in een andere schrijfwijze, zoals `127.1`, worden geweigerd. |
| Inloggen | Sleutel in de header `Authorization`, zonder "Bearer" [25] |
| Limiet | Alleen op `POST /posts`: 100 per uur in de cloud, 90 per uur zelf gehost [25]. Het meegeleverde `docker-compose.yaml` zet `API_LIMIT` op 30 [10]. De app volgt daarom de headers `X-RateLimit-Remaining`, `X-RateLimit-Reset` en `Retry-After`, en rekent niet met een vast getal. |
| Uploaden | Alleen mp4, tot 1 GB per video [10] |

**Gebruikte aanroepen**

| Aanroep | Doel |
|---|---|
| `GET /is-connected` | Koppeling testen. Geeft `{"connected": true}`. Een onbekende sleutel geeft 401 met een uitleg in `msg`, ook als er geen abonnement is. |
| `GET /integrations` | Kanalen ophalen, met onder meer `id`, `name`, `identifier`, `picture`, `disabled` en `refreshNeeded` |
| `POST /upload` | Clip uploaden als `multipart/form-data`, veld `file`. Geeft `id` en `path` terug. |
| `POST /posts` | Bericht maken met type `draft`, `schedule` of `now`. Geeft `[{"postId", "integration"}]` terug. |
| `GET /posts` | Status bijwerken en berichten terugvinden. `startDate` en `endDate` zijn verplicht. Geeft per bericht `id`, `content`, `publishDate`, `state` (`DRAFT`, `QUEUE`, `PUBLISHED`, `ERROR`), `error`, `releaseURL`, `settings` en `integration`, en met `includeAttachments=true` ook `attachments`. Berichten van een verwijderd kanaal ontbreken. |
| `DELETE /posts/{id}` | Bericht verwijderen. Een bericht dat al weg is, geeft 404 of 500 [25]. |

### 9.2 Voorbeeld van een bericht

```json
{
  "type": "schedule",
  "date": "2027-01-15T17:00:00.000Z",
  "shortLink": false,
  "tags": [],
  "posts": [
    {
      "integration": { "id": "KANAAL_ID" },
      "value": [
        { "content": "<p>Tekst bij de clip</p>", "image": [{ "id": "MEDIA_ID", "path": "MEDIA_PAD" }] }
      ],
      "settings": { "__type": "youtube", "title": "Titel van maximaal 100 tekens", "type": "public" }
    }
  ]
}
```

- **`content` is HTML.** Elke regel wordt een eigen `<p>`, met `&`, `<` en `>` als code. Zonder `<p>` plaatst Postiz een `&` als `&amp;` [10].
- **Een datum in het verleden** plaatst Postiz direct [10]. De app weigert die daarom.
- **Ook een concept** moet geldige instellingen hebben [10].

**Limieten en verplichte instellingen per kanaal** [10] (`settings.__type` is de `identifier` van het kanaal):

| Kanaal | Tekst | Verplichte velden |
|---|---|---|
| `youtube` | 5.000 | `title` (1 tot 100 tekens), `type`: `public`, `private` of `unlisted`. YouTube weigert `<` en `>` in titel en beschrijving [36]. |
| `instagram`, `instagram-standalone` | 2.200 | `post_type`: `post` of `story` |
| `tiktok` | 2.000 | `privacy_level`: `PUBLIC_TO_EVERYONE`, `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR` of `SELF_ONLY`. `duet`, `stitch`, `comment`, `brand_content_toggle` en `brand_organic_toggle`: `true` of `false`. `autoAddMusic`: `yes` of `no`, werkt alleen bij foto's. `content_posting_method`: `DIRECT_POST` of `UPLOAD`. |
| `tiktok-business` | 2.200 | Als `tiktok` |
| `facebook` | 63.206 | Geen |
| `linkedin`, `linkedin-page` | 3.000 | Geen |

Postiz telt de tekst in UTF-16-eenheden: de meeste emoji tellen dus voor twee. Bij de YouTube-titel telt een emoji voor één.

Andere kanalen toont de app als "niet ondersteund" `[inference]`. Elk heeft eigen regels voor video. Een gok zou pas misgaan op het moment van plaatsen.

### 9.3 Beperkingen per platform

- **TikTok:** zolang een eigen TikTok-app niet door de controle is, zijn berichten alleen privé zichtbaar. Dan kunnen er maximaal 5 gebruikers per 24 uur plaatsen, met accounts die op privé staan [3]. Wie Postiz zelf host, heeft hiermee te maken. De app toont deze uitleg.
- **TikTok met `UPLOAD`:** de video komt in de inbox van de TikTok-app, zonder tekst en instellingen. De gebruiker rondt het daar binnen 24 uur af [10].
- **YouTube:** voor zelf gehoste Postiz heb je een eigen Google-project met OAuth nodig [27].
- **Eigen server:** Instagram haalt de video op via het adres uit `path` [10]. Een server die alleen thuis bereikbaar is, werkt daar dus niet `[inference]`.
- **Eenvoudigste route** `[inference]`: Postiz Cloud, omdat eigen developer-apps dan niet nodig zijn. Controleer vooraf prijs en voorwaarden.

### 9.4 Flow

1. De gebruiker kiest een of meer goedgekeurde clips.
2. De app stelt een titel, tekst en hashtags voor, per kanaal aanpasbaar.
3. De gebruiker kiest **Concept** (standaard), **Inplannen** of **Nu plaatsen**. Voor "Nu plaatsen" is een extra bevestiging nodig.
4. De app controleert tekenlimieten, rechten en bronvermelding vóór het uploaden. De bronvermelding die bij de rechtenkeuze is opgeslagen, moet letterlijk in de tekst staan. De app bewaart die zonder `<` en `>`, omdat YouTube die weigert. Een Instagram-story en TikTok met `UPLOAD` tonen de tekst niet en kunnen dan dus niet. Inplannen kan tot een jaar vooruit.
5. Mislukt één kanaal, dan blijven de andere staan. Opnieuw proberen maakt geen dubbele berichten.
6. Verwijderen haalt een concept of gepland bericht ook uit Postiz. Staat het bericht al online, dan verwijdert de app niets en meldt hij dat. "Alleen hier verwijderen" neemt geen contact op met Postiz.

### 9.5 Nooit dubbel plaatsen

Postiz heeft geen bescherming tegen dubbele berichten: twee keer `POST /posts` geeft twee berichten [10]. De app regelt dat zelf.

- Elke publicatie staat in de database vóór de eerste aanroep. Elke stap (uploaden, bericht maken) wordt opgeslagen voordat de volgende begint. Opnieuw proberen gaat verder bij de stap die mislukte.
- Vlak vóór `POST /posts` legt de app vast dat het bericht wordt gemaakt. Breekt de verbinding dan af, of stopt de app, dan is de uitkomst onbekend (`unknown_outcome`).
- Bij een onbekende uitkomst zoekt de app het bericht eerst in Postiz, via `GET /posts`:
  1. op `trendknip_id`, een eigen kenmerk in `settings`. Postiz bewaart onbekende instellingen en geeft ze terug [10].
  2. ontbreekt dat, bijvoorbeeld na een wijziging in Postiz: op kanaal en het ID van de geüploade video.
  3. geeft een oudere server geen van beide terug: op kanaal, tekst en tijdstip.
- Pas als het bericht zeker ontbreekt, maakt de app het opnieuw. Binnen 2 minuten na de afgebroken aanroep geldt "niet gevonden" niet als zeker, want de server kan nog bezig zijn `[inference]`. Ook als het kanaal niet meer in het account zit, is er geen zekerheid.
- De app zoekt vanaf 2 dagen vóór het aanmaken tot ruim een jaar vooruit, want de gebruiker kan een bericht in Postiz verplaatsen.
- Blijft er twijfel, dan zegt de app dat en beslist de gebruiker. Dat geldt ook als het platform de plaatsing niet bevestigde: Postiz geeft dan een fout zonder uitleg, of de tekst dat het kanaal opnieuw gekoppeld moet worden. Die tekst gebruikt Postiz ook als het platform het bericht al had aangenomen [10].
- Elk risico is een eigen vraag. Wie accepteert dat een bericht misschien dubbel komt, heeft nog niet geaccepteerd dat het nu direct online gaat.
- Staat dezelfde clip al op een andere manier klaar voor hetzelfde kanaal, dan kan de mislukte publicatie niet opnieuw.
- Opnieuw proberen controleert de clip, de rechten en het kanaal nog een keer. Het verstuurt alleen de video die de gebruiker koos: is die weg, of is de clip sindsdien gewijzigd, dan weigert de app.
- Na een herstart gaat niets vanzelf verder. "Nu plaatsen" van langer dan 10 minuten geleden vraagt een nieuwe bevestiging.

### 9.6 Een trage of vreemde server

Een aanroep duurt in totaal hooguit 30 seconden, of 60 bij het maken van een bericht. Uploaden mag langer, afhankelijk van de grootte. Een antwoord groter dan 16 MB wordt afgebroken. Aanroepen naar Postiz hebben eigen threads, zodat de rest van de app blijft werken `[inference]`.

---

## 10. Interface en thema's

### 10.1 Uitgangspunten

- Taal: Nederlands en Engels, alle teksten in vertaalbestanden
- De video is het middelpunt. De bediening eromheen blijft rustig.
- Eén hoofdactie per scherm. Knoppen zeggen wat er gebeurt: "Highlights zoeken", niet "Start".
- Lege schermen vertellen wat de volgende stap is.
- Alles is met het toetsenbord te bedienen. Contrast is minimaal 4,5:1 voor tekst.
- De instelling "Minder beweging" van het systeem wordt gevolgd.

### 10.2 Schermen

| Scherm | Inhoud |
|---|---|
| Eerste start | Taal, privacy en voorwaarden, YouTube-sleutel, AI-methode, model downloaden. Elke stap is over te slaan, behalve het akkoord. |
| Ontdekken | Feed, filters, onderwerpen beheren, status van de synchronisatie |
| Videodetail | Speler, gegevens, rechtenkeuze, bron, "Highlights zoeken" |
| Projecten | Alle video's met voortgang en resultaten |
| Bewerken | Ranglijst, speler, transcript, stijl |
| Publiceren | Clips, teksten per kanaal, kalender |
| Instellingen | App: uiterlijk, opslag, updates, over. Video's vinden: trends, importeren. Clips maken: highlights kiezen, transcriptie, clips, ondertitels, exporteren. Publiceren: Postiz. |

```
Ontdekken
┌──────────┬──────────────────────────────────────────────────────────────┐
│ TrendKnip│  Ontdekken                    Bijgewerkt 14:05  [Nu bijwerken]│
│          │  [Alles] [Populair] [AI] [Ondernemen] [+ Onderwerp]           │
│ Ontdekken│  Nederland ▾   Laatste 7 dagen ▾   Licentie ▾                 │
│ Projecten│ ┌───────────────┐ ┌───────────────┐ ┌───────────────┐         │
│ Publiceer│ │   miniatuur   │ │   miniatuur   │ │   miniatuur   │         │
│          │ │         18:42 │ │       1:04:10 │ │         32:07 │         │
│          │ ├───────────────┤ ├───────────────┤ ├───────────────┤         │
│          │ │ Titel         │ │ Titel         │ │ Titel         │         │
│ Instel.  │ │ Kanaal, views │ │ Kanaal, views │ │ Kanaal, views │         │
└──────────┴─┴───────────────┴─┴───────────────┴─┴───────────────┴─────────┘

Bewerken
┌──────────┬───────────────────┬──────────────────┬───────────────────────┐
│          │ 10 clips          │   ┌──────────┐   │ Transcript            │
│          │ 91  Titel   0:42  │   │          │   │ woorden, aanklikbaar  │
│          │ 86  Titel   0:31  │   │   9:16   │   │                       │
│          │ 78  Titel   0:58  │   │  speler  │   │ Ondertitels           │
│          │ 74  Titel   0:25  │   │          │   │ stijl, kleur, positie │
│          │                   │   └──────────┘   │                       │
│          │                   │  ├──[====]────┤  │ [Goedkeuren][Exporteer]│
└──────────┴───────────────────┴──────────────────┴───────────────────────┘
```

### 10.3 Themasysteem

Een thema is een JSON-bestand met tokens. De interface gebruikt uitsluitend deze tokens, nooit losse kleurcodes. Thema's wisselen direct, zonder herstart.

```json
{
  "id": "montage",
  "name": "Montage",
  "mode": "dark",
  "colors": {
    "bg": "#1B2430", "surface": "#253142", "text": "#F2F5F8", "muted": "#A9B7C6",
    "accent": "#FFC94A", "onAccent": "#1B2430", "good": "#6FD3A0", "bad": "#FF8E84"
  },
  "shape": { "radius": 6 },
  "type": { "scale": 1.0 },
  "density": "comfortable"
}
```

| Meegeleverd thema | bg | surface | text | muted | accent | onAccent | good | bad |
|---|---|---|---|---|---|---|---|---|
| Montage (donker) | `#1B2430` | `#253142` | `#F2F5F8` | `#A9B7C6` | `#FFC94A` | `#1B2430` | `#6FD3A0` | `#FF8E84` |
| Daglicht (licht) | `#F3F6F9` | `#FFFFFF` | `#17212C` | `#526171` | `#1F5FBF` | `#FFFFFF` | `#1B7547` | `#B3322A` |
| Hoog contrast | `#000000` | `#000000` | `#FFFFFF` | `#E0E0E0` | `#FFE600` | `#000000` | `#5CFFA1` | `#FF9C94` |

Alle tekst- en statuskleuren hierboven zijn doorgerekend en halen minstens 4,5:1 op `bg` en `surface`.

**De gebruiker kan**

- het systeemthema volgen, of een vast licht of donker thema kiezen
- een thema dupliceren en kleuren, hoeken, lettergrootte en dichtheid aanpassen, met direct voorbeeld
- een waarschuwing en een voorgestelde kleur krijgen als het contrast te laag is
- thema's exporteren, importeren en herstellen

Een geïmporteerd thema mag alleen bekende tokens met geldige waarden bevatten. Eigen CSS is niet toegestaan.

**Grenzen voor contrast**

- Onder 4,5:1 toont de editor een waarschuwing met de gemeten waarde en een voorgestelde kleur. Opslaan mag.
- Komt de gewone tekst op `bg` of `surface` niet aan 2,5:1, dan is het thema niet te kiezen en in de editor niet op te slaan. Anders kan de gebruiker de weg terug niet meer lezen `[inference]`.

---

## 11. Updates

Er zijn drie soorten updates, samen op één scherm.

| Soort | Hoe | Terugdraaien |
|---|---|---|
| **App** | Tauri-updater, met `latest.json` en ondertekende bestanden op GitHub Releases | Vorige installer opnieuw installeren |
| **yt-dlp** (als de module aan staat) | Nieuwe versie in een eigen map, eerst testen, dan pas omschakelen | Knop "Vorige versie" |
| **Spraakmodellen** | Downloaden en verwijderen, met grootte en controle van de hash | Ander model kiezen |

**Instellingen:** automatisch controleren (standaard aan), automatisch downloaden (standaard uit), en kanaal Stabiel of Bèta. De app installeert nooit een update tijdens een lopende taak.

- De app zoekt bij elke start en daarna één keer per dag naar een nieuwe versie van zichzelf. Voor yt-dlp gebeurt dat hooguit één keer per dag, en alleen als de module aan staat.
- Een update van de app wordt pas geïnstalleerd als de gebruiker daarvoor kiest. yt-dlp wordt met "automatisch downloaden" vanzelf bijgewerkt, zodra er niets loopt.
- Lopende taken zijn een analyse, een export, een modeldownload en een update van yt-dlp. Kan de app niet vaststellen of er iets loopt, dan installeert hij niet.
- Na "Vorige versie" komt de verlaten versie van yt-dlp niet vanzelf terug.

**Eisen**

- Elke app-update heeft een geldige handtekening van Tauri. De privésleutel staat alleen in GitHub Secrets, met een reservekopie op een veilige plek. Zonder die sleutel kunnen bestaande installaties geen updates meer krijgen `[inference]`.
- De updater moet de bestanden zonder inloggen kunnen ophalen. Bij een privérepo is dus een aparte openbare repo voor releases nodig, of een andere openbare locatie `[inference]`.
- Vóór een databasewijziging maakt de app een reservekopie. Daarin staan geen gegevens van YouTube, omdat een reservekopie langer blijft dan 30 dagen. "Alle YouTube-gegevens wissen" schoont ook bestaande reservekopieën op.
- Voor yt-dlp volgt het ontwerp het patroon van `zhouxiaoka/autoclip`: mappen per versie, een proefimport in een apart proces en daarna één wijziging van de verwijzing [4].

---

## 12. Datamodel, API en instellingen

### 12.1 Nieuwe tabellen

De basiscode heeft al `sources`, `jobs`, `transcripts`, `clips`, `clip_edits` en `exports`. Voeg deze toe met een nieuwe migratie. Pas bestaande migraties nooit aan.

```sql
CREATE TABLE feed_sources (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('popular','topic','channel')),
  label TEXT NOT NULL,                -- leeg bij de standaardbron, de interface geeft de naam
  params_json TEXT NOT NULL,          -- regio, categorie, zoekterm, kanaal
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  last_attempt_at TEXT,               -- bepaalt wanneer de bron weer aan de beurt is
  last_synced_at TEXT,                -- laatste keer gelukt
  last_error TEXT
);

CREATE TABLE feed_videos (
  video_id TEXT PRIMARY KEY,          -- YouTube-ID
  title TEXT NOT NULL,
  channel_id TEXT NOT NULL, channel_title TEXT NOT NULL,
  category_id TEXT,
  thumbnail_url TEXT NOT NULL, published_at TEXT NOT NULL,
  duration_s INTEGER NOT NULL, view_count INTEGER,
  license TEXT NOT NULL,              -- 'youtube' of 'creativeCommon'
  live_state TEXT NOT NULL,           -- 'none', 'live' of 'upcoming'
  language TEXT,
  first_seen_at TEXT NOT NULL,
  refreshed_at TEXT NOT NULL          -- vernieuwen of verwijderen binnen 30 dagen
);

CREATE TABLE feed_items (             -- het antwoord van YouTube per synchronisatie
  feed_source_id TEXT NOT NULL REFERENCES feed_sources(id) ON DELETE CASCADE,
  synced_at TEXT NOT NULL,            -- vorige lijsten blijven 2 dagen, zodat niets verspringt
  video_id TEXT NOT NULL REFERENCES feed_videos(video_id) ON DELETE CASCADE,
  position INTEGER NOT NULL,
  PRIMARY KEY (feed_source_id, synced_at, video_id)
);

CREATE TABLE feed_marks (             -- keuze van de gebruiker, blijft bestaan
  video_id TEXT PRIMARY KEY,
  state TEXT NOT NULL CHECK (state IN ('seen','saved','hidden')),
  updated_at TEXT NOT NULL
);

CREATE TABLE feed_hidden_channels (   -- keuze van de gebruiker, blijft bestaan
  channel_id TEXT PRIMARY KEY,
  channel_title TEXT,                 -- leeg als de naam ouder is dan 30 dagen
  refreshed_at TEXT NOT NULL,
  hidden_at TEXT NOT NULL
);

CREATE TABLE source_rights (
  source_id TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
  basis TEXT NOT NULL CHECK (basis IN ('own','permission','creative_commons')),
  note TEXT, attribution TEXT,
  confirmed_at TEXT NOT NULL
);
ALTER TABLE sources ADD COLUMN file_changed_at TEXT NOT NULL DEFAULT '';  -- bestand gekozen, opgehaald of verwijderd
ALTER TABLE sources ADD COLUMN large_confirmed INTEGER NOT NULL DEFAULT 0;  -- bevestiging uit 7.2

CREATE TABLE quota_usage (
  day_pacific TEXT NOT NULL,
  bucket TEXT NOT NULL CHECK (bucket IN ('search','general')),
  used INTEGER NOT NULL DEFAULT 0,
  manual INTEGER NOT NULL DEFAULT 0,  -- deel van used waar de gebruiker om vroeg
  PRIMARY KEY (day_pacific, bucket)
);

CREATE TABLE publications (              -- geen verwijzingen: blijft bestaan als clip en export weg zijn
  id TEXT PRIMARY KEY,                -- ook het kenmerk waaraan de app het bericht in Postiz herkent
  batch_id TEXT NOT NULL,             -- publicaties uit één opdracht delen de upload
  clip_id TEXT NOT NULL, clip_title TEXT NOT NULL,
  export_id TEXT NOT NULL,
  integration_id TEXT NOT NULL, channel_name TEXT NOT NULL, provider TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('draft','schedule','now')),
  content TEXT NOT NULL, title TEXT NOT NULL, settings_json TEXT NOT NULL,
  own_contribution TEXT NOT NULL,     -- antwoord op "Wat voeg je zelf toe?"
  scheduled_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending','uploaded','draft','scheduled','published','failed')),
  media_id TEXT, media_path TEXT,
  create_started_at TEXT,             -- gezet vóór het maken van het bericht, zie 9.5
  remote_post_id TEXT, remote_url TEXT,
  error_code TEXT, error TEXT, retry_at TEXT, failed_at TEXT,
  created_at TEXT NOT NULL
);
```

Thema's en ondertitelstijlen van de gebruiker staan als JSON-bestanden in de datamap, zodat ze makkelijk te delen zijn.

### 12.2 Interne API

Alle routes staan onder `/api` en vereisen het sessietoken.

| Route | Doel |
|---|---|
| `GET /discover/feed` | Feed met filters en paginering |
| `POST /discover/sync` | Nu bijwerken |
| `GET, POST, PATCH, DELETE /discover/sources` | Onderwerpen en kanalen beheren |
| `PUT /discover/videos/{id}/mark` | Bewaren, verbergen of als gezien markeren |
| `GET /discover/quota` | Verbruik en resterend tegoed |
| `POST /sources/upload` | Bestand importeren |
| `PUT /sources/{id}/rights` | Rechtenkeuze opslaan |
| `POST /jobs`, `GET /jobs/{id}/events` | Analyse starten en voortgang volgen (SSE) |
| `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` | Annuleren en hervatten |
| `GET, PATCH /clips/{id}` | Clip lezen en bewerken |
| `POST /clips/{id}/export` | Exporteren |
| `GET /publish/channels`, `POST /publish`, `GET /publish/calendar` | Postiz, volledig in [docs/API.md](docs/API.md) |
| `GET, PUT /settings`, `PUT, DELETE /settings/secrets/{naam}` | Instellingen, sleutels alleen schrijven |
| `GET /updates`, `POST /updates/{onderdeel}` | Onderdelen bijwerken |

`POST /jobs` geeft fout `409 rights_required` als de rechtenkeuze ontbreekt. De controle zit dus ook in de backend, niet alleen in de knop.

### 12.3 Sleutels

`youtube_api_key`, `anthropic`, `openai`, `gemini` en `postiz_api_key` staan in Sleutelhanger (macOS) of Referentiebeheer (Windows). De interface toont alleen of een sleutel is ingesteld. Lukt opslaan daar niet, dan meldt de app dat. Hij bewaart de sleutel nooit ongemerkt als leesbare tekst.

---

## 13. Beveiliging, privacy en kwaliteit

### 13.1 Lokale server

Een website in de browser van de gebruiker kan proberen de lokale server aan te spreken. Daarom:

- luistert de server alleen op `127.0.0.1`, op een willekeurige vrije poort
- maakt Tauri bij elke start een nieuw geheim token, verplicht bij elke aanroep
- controleert de server `Host` en `Origin`, en staat CORS alleen toe voor de app zelf
- krijgen video's in de speler een tijdelijke, ondertekende link, omdat een videospeler geen eigen headers kan meesturen
- valideert de server bestandspaden, zodat niemand buiten de datamap kan lezen

### 13.2 Overige maatregelen

- Tauri krijgt alleen de rechten die nodig zijn. De interface mag geen willekeurige opdrachten starten.
- FFmpeg wordt aangeroepen met een lijst argumenten, nooit via een shell.
- Titels, beschrijvingen en transcripts worden altijd als tekst getoond, nooit als HTML.
- Logbestanden bevatten geen sleutels en geen volledige transcripts.
- Afhankelijkheden staan vast in lockfiles. CI controleert op bekende kwetsbaarheden en gelekte sleutels.

### 13.3 Privacy

- Geen telemetrie. "Foutrapport maken" slaat een bestand op dat de gebruiker zelf kan bekijken en versturen.
- Vóór het eerste gebruik van een AI-dienst meldt de app dat transcripttekst naar die dienst gaat.
- "Alle YouTube-gegevens wissen" verwijdert de feed, de cache, bewaarde en verborgen video's en gevolgde kanalen. Eigen onderwerpen en projecten blijven. Daarna vult de feed zich pas weer bij de volgende synchronisatie.
- Bij video's van herkenbare personen herinnert de app eraan dat toestemming nodig kan zijn.

### 13.4 Kwaliteitsdoelen `[inference]`

| Doel | Waarde |
|---|---|
| Venster zichtbaar | Binnen 3 seconden |
| Backend klaar | Binnen 10 seconden, met zichtbare laadstatus |
| Feed uit de cache | Binnen 1 seconde |
| Installer | Maximaal 500 MB, zonder spraakmodellen |
| Afwijking tussen beeld en geluid | Maximaal 80 milliseconden |
| Herstel na een crash | Taak gaat verder bij de laatste afgeronde stap |

### 13.5 Tests

| Soort | Dekt |
|---|---|
| Unit | Quotum, 30-dagenregel, filters, clipgrenzen, ondertitels, thema-validatie |
| API | Alle routes, ook zonder token, zonder rechtenkeuze en met een verkeerde `Origin`. Import met nagebootste antwoorden: gelukt, geweigerd en geannuleerd. |
| Contract | YouTube en Postiz met nagebootste antwoorden. Geen echte berichten in CI. |
| Beeld | Echte export van een zelf gegenereerde video, controle op formaat, ondertitels en geluid |
| Interface | Playwright: eerste start, feed, analyse, bewerken, thema wisselen |
| Installatie | macOS en Windows: installeren, starten, voorbeeldclip maken, updaten, verwijderen |

---

## 14. Bouwplan

Eén cloudsessie werkt alle fasen achter elkaar uit. Elke fase is een eigen pull request, of enkele kleine. De volgorde pakt de grootste technische risico's eerst aan: een installeerbare app op twee systemen, en daarna pas functies.

| Fase | Resultaat | Klaar als |
|---|---|---|
| **0. Basis** | Mapindeling, lint, tests, CI, licentiebestanden | CI is groen. Overgenomen code heeft een herkomstvermelding. |
| **1. Installeerbare app** | Tauri start Python, toont één scherm en heeft een updater | Installeren, starten, afsluiten en updaten werkt op macOS en Windows. Er blijven geen processen of oude bestanden achter. |
| **2. Clips uit eigen bestanden** | Import, transcriptie, highlights, kader, ondertitels, export | Een testvideo levert afspeelbare 9:16-clips met leesbare ondertitels op, op beide systemen. Hervatten na afsluiten werkt. |
| **3. Ontdekken** | Feed, onderwerpen, kanalen, synchronisatie, detailpagina | De feed werkt zichzelf bij binnen het quotum. Oude records verdwijnen na 30 dagen. |
| **4. Van trend naar clip** | Rechtenkeuze, importmodule uit 7.2 en terugval op een eigen bestand | Eén klik na de rechtenkeuze levert highlights op. Analyse zonder rechtenkeuze is onmogelijk, ook via de API. Bij een weigering door YouTube werkt **Bestand kiezen** zonder opnieuw te beginnen. |
| **5. Publiceren** | Postiz-koppeling, teksten per kanaal, kalender | Een concept verschijnt in een testaccount. Opnieuw proberen geeft geen dubbele berichten. |
| **6. Aanpassen** | Thema-editor, ondertitelstijlen, talen, updatescherm | Een thema is te maken, exporteren en importeren. Contrast wordt bewaakt. |
| **7. Release 1.0** | Handleiding, privacybeleid, ondertekening volgens B3 | Alle tests uit 13.5 zijn geslaagd op echte computers. |

### 14.1 Starten in een Claude-cloudsessie

**Omgeving**

- De sessie draait op Ubuntu 24.04 (x86-64) met ongeveer 4 processorkernen, 16 GB geheugen en 30 GB schijfruimte [19]. Python, Node en Rust zijn aanwezig.
- Zet netwerktoegang op **Limited** met **Allow package managers** aan. Dat dekt npm, PyPI, crates.io en GitHub [19].
- Voeg bij **Allowed domains** toe: `huggingface.co` en `*.huggingface.co` voor spraakmodellen, en `ffmpeg.martin-riedl.de` als je het downloadscript wilt testen. Deze staan niet in de standaardlijst. Modelbestanden kunnen via extra domeinen lopen `[unverified]`.
- Een installatiescript van langer dan ongeveer vijf minuten wordt niet gecachet [19]. Installeer zware onderdelen dus apart.
- Installers bouw en test je via GitHub Actions, niet in de sessie.

**Eerste opdracht om te plakken**

> Lees CLAUDE.md, README.md en SPECIFICATION.md volledig. Werk daarna het hele programma uit volgens het bouwplan in hoofdstuk 14, fase voor fase, met per fase een eigen branch en pull request. Volg de werkwijze in CLAUDE.md. Begin met fase 0.

De werkafspraken voor de sessie staan in [CLAUDE.md](CLAUDE.md). Een cloudsessie leest dat bestand uit de repo [19].

---

## 15. Besluiten

### 15.1 Genomen

| Nr. | Besluit | Datum | Afweging |
|---|---|---|---|
| **B1** | Een trending video komt in de app via import met yt-dlp, na een rechtenkeuze per video. Een eigen bestand kiezen blijft altijd mogelijk. | 30 december 2026 | Het makkelijkst in gebruik. Bekend en aanvaard: dit botst met de voorwaarden uit 3.1, ook bij Creative Commons, en kan API-toegang kosten `[inference]`. Heroverweeg dit vóór een openbare release. |
| **B2** | De repo is privé. Dit is een voorlopige keuze. | 30 december 2026 | Privé kan later openbaar worden. Voor app-updates is vóór fase 7 een openbare repo voor releases nodig, of deze repo wordt openbaar. Test de updater tot die tijd met een lokale server. |
| **B5** | De naam is TrendKnip. | 30 december 2026 | Zoeken op naam gaf geen GitHub-repo's. Domeinen en merken zijn niet gecontroleerd. |

### 15.2 Open

| Nr. | Besluit | Opties | Advies `[inference]` | Nodig vóór |
|---|---|---|---|---|
| **B3** | Ondertekening | Geen, alleen Apple, of beide | Geen voor eigen gebruik. Apple zodra anderen de app installeren. | Fase 7 |
| **B4** | Postiz Cloud of zelf hosten? | Cloud, eigen server | Cloud om te beginnen, vanwege de TikTok-controle | Fase 5 |

---

## 16. Risico's

| Risico | Kans | Gevolg | Maatregel |
|---|---|---|---|
| Downloaden botst met de regels van YouTube | Hoog | API-toegang kwijt, claims | Rechtenkeuze in de backend, module standaard uit, heroverwegen vóór een openbare release |
| YouTube weigert downloads | Hoog | Import werkt niet | Eigen bestand kiezen, yt-dlp los bijwerken |
| Herplaatste clips krijgen weinig bereik | Hoog | Weinig resultaat voor de gebruiker | Eigen inbreng stimuleren, eigen kanaal als bron |
| Trending bevat vooral muziek, films en games | Zeker | Feed minder relevant | Onderwerpen en kanalen |
| Verpakken van Python geeft problemen | Middel | Vertraging | Fase 1 eerst, bewezen aanpak volgen |
| Oude bestanden blijven achter na een update | Middel | App start niet | Opruimen in de installer, updatetest |
| Transcriptie op de Mac is traag | Middel | Lang wachten | Klein model standaard, later whisper.cpp |
| Kadrering volgt de verkeerde persoon | Middel | Onbruikbare clip | Handmatig kader, vaste testset |
| API's van YouTube, Postiz of TikTok veranderen | Middel | Onderdeel valt uit | Losse modules, contracttests, updates |
| Basiscode wordt niet meer onderhouden | Middel | Zelf onderhouden | Code staat in eigen repo, klein genoeg |

---

## 17. Bronnen

Geraadpleegd op 30 december 2026, tenzij anders vermeld. Enkele pagina's kwamen uit een eerder opgeslagen kopie. Controleer regels en prijzen opnieuw vóór een release.

1. YouTube Data API, wijzigingen: [revision history](https://developers.google.com/youtube/v3/revision_history)
2. Broncode en documentatie van [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip), commit `5d0eac3`
3. TikTok: [Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines) en [Direct Post](https://developers.tiktok.com/doc/content-posting-api-get-started)
4. Broncode en documentatie van [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip), commit `3cb261f`, met name `desktop-build.yml`, `docs/CODE_SIGNING.md`, `installer-hooks.nsh` en `ytdlp_runtime.py`
5. [Servicevoorwaarden van YouTube](https://www.youtube.com/static?template=terms), kopie van 15 oktober 2026
6. [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies), met name III.A, III.D.1, III.E.1, III.E.4, III.E.6 en III.F.2
7. PPC Land: [Re-uploaded Shorts lose reach](https://ppc.land/re-uploaded-shorts-lose-reach-as-youtube-favours-original-clips/)
8. YouTube Help: [beleid voor kanalen met inkomsten](https://support.google.com/youtube/answer/1311392)
9. TechCrunch: [Meta en niet-originele content](https://techcrunch.com/2025/07/14/following-youtube-meta-announces-crackdown-on-unoriginal-facebook-content)
10. [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app), licentie en broncode, commit `ac644b1`
11. [yt-dlp README](https://github.com/yt-dlp/yt-dlp)
12. PyPI: [mediapipe](https://pypi.org/project/mediapipe/)
13. Tauri: [Windows Installer](https://v2.tauri.app/distribute/windows-installer/)
14. BleepingComputer: [Windows 10 ESU tot oktober 2027](https://www.bleepingcomputer.com/news/microsoft/microsoft-quietly-extends-free-windows-10-esu-support-to-october-2027/amp/)
15. Tauri-melding [#15134](https://github.com/tauri-apps/tauri/issues/15134)
16. Apple: [runtime protection in macOS Sequoia](https://developer.apple.com/news/?id=saqachfa) en [Gatekeeper](https://support.apple.com/en-kz/guide/platform-support/review-gatekeeper-security-technology-runtime-supbb8762b42/26/web/28)
17. Flavio Copes: [Open Anyway voorkomen](https://flaviocopes.com/macos-open-anyway/)
18. Microsoft Learn: [Code signing options](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options)
19. Claude Code: [cloudsessies](https://code.claude.com/docs/en/claude-code-on-the-web) en [cloudomgevingen](https://code.claude.com/docs/en/cloud-environments.md)
20. GitHub: [facturering van Actions](https://docs.github.com/billing/managing-billing-for-your-products/managing-billing-for-github-actions)
21. YouTube Data API: [quotakosten](https://developers.google.com/youtube/v3/determine_quota_cost)
22. YouTube Data API: [videos.list](https://developers.google.com/youtube/v3/docs/videos/list)
23. yt-dlp wiki: [EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS)
24. Codersera: [faster-whisper en whisper.cpp vergeleken](https://codersera.com/blog/faster-whisper-vs-whisper-cpp-speech-to-text-2026/)
25. Postiz: [Public API](https://docs.postiz.com/public-api), [OpenAPI](https://docs.postiz.com/public-api/openapi.json) en [bekende problemen](https://docs.postiz.com/general/troubleshooting/known-issues)
26. [gitroomhq/postiz-n8n](https://github.com/gitroomhq/postiz-n8n)
27. Postiz: [YouTube instellen](https://docs.postiz.com/providers/youtube)
28. YouTube Data API: [search.list](https://developers.google.com/youtube/v3/docs/search/list)
29. YouTube Data API: [channels.list](https://developers.google.com/youtube/v3/docs/channels/list) en [playlistItems.list](https://developers.google.com/youtube/v3/docs/playlistItems/list)
30. YouTube Data API: [videoCategories.list](https://developers.google.com/youtube/v3/docs/videoCategories/list)
31. YouTube Data API: [machineleesbare beschrijving](https://www.googleapis.com/discovery/v1/apis/youtube/v3/rest), revisie 20261222. De pagina van `search.list` noemt het maximum niet, deze beschrijving wel.
32. Google Cloud: [API-sleutels gebruiken](https://docs.cloud.google.com/docs/authentication/api-keys-use)
33. YouTube Data API: [foutmeldingen](https://developers.google.com/youtube/v3/docs/errors)
34. YouTube: [Required Minimum Functionality](https://developers.google.com/youtube/terms/required-minimum-functionality) en [IFrame API, fout 153](https://developers.google.com/youtube/iframe_api_reference)
35. YouTube Help: [video's insluiten](https://support.google.com/youtube/answer/171780)
36. YouTube Data API: [videos](https://developers.google.com/youtube/v3/docs/videos), `snippet.title` en `snippet.description`
37. Microsoft Learn: [SmartScreen-reputatie](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
38. Microsoft Support: [Smart App Control, veelgestelde vragen](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003)
