# Voortgang

Bijgewerkt bij elke fase. Het bouwplan staat in [SPECIFICATION.md, hoofdstuk 14](../SPECIFICATION.md#14-bouwplan).

| Fase | Status | Branch |
|---|---|---|
| 0. Basis | Klaar voor review | `claude/fase-0-basis` |
| 1. Installeerbare app | Klaar voor review, nog te testen op macOS en Windows | `claude/fase-1-installeerbare-app` |
| 2. Clips uit eigen bestanden | Klaar voor review, nog te testen op macOS en Windows | `claude/fase-2-clips` |
| 3. Ontdekken | Klaar voor review, nog te testen met een echte YouTube-sleutel | `claude/fase-3-ontdekken` |
| 4. Van trend naar clip | Klaar voor review, nog te testen met de echte YouTube | `claude/fase-4-van-trend-naar-clip` |
| 5. Publiceren | Klaar voor review, nog te testen met een echt Postiz-account | `claude/fase-5-publiceren` |
| 6. Aanpassen | Klaar voor review, nog te testen op macOS en Windows | `claude/fase-6-aanpassen` |
| 7. Release 1.0 | Documenten klaar voor review. De release zelf wacht op tests op macOS en Windows. | `claude/fase-7-release` |

## Fase 0: basis

**Af**

- Mapindeling volgens hoofdstuk 5.4
- Verwerkingscode uit `artbyjazi/autoclip`, vastgezet op commit `5d0eac3`, met tests en herkomst in `THIRD_PARTY_NOTICES.md`
- Lint, typecontrole en tests voor Python en TypeScript
- CI met controle op kwetsbaarheden en gelekte sleutels
- Licentie MIT, zoals voorgesteld in de README

**Bewust niet overgenomen**

- Download met browsercookies (hoofdstuk 7.2 verbiedt dit)
- Sleutels als leesbare tekst bewaren als de sleutelhanger ontbreekt (hoofdstuk 12.3)
- Opdrachtregelprogramma, Docker en sprekerherkenning met WhisperX. Die laatste vraagt PyTorch en een los account.

## Fase 1: installeerbare app

**Af**

- Tauri start de Python-backend met een nieuw sessietoken, bewaakt hem en ruimt alle processen op bij afsluiten
- Beveiligde lokale server volgens hoofdstuk 13.1
- Updater met controle van de handtekening en het versienummer
- Meegeleverde Python en FFmpeg met vaste versies en hashcontrole. Gecomprimeerd ongeveer 370 MB op Linux.
- Buildscripts, installatietests en de workflow `Desktop installers`

**Getest op Linux:** starten, afsluiten, een harde stop, een update vinden en downloaden, en een vervalste update weigeren. De Windows-installer is met lege testbestanden onder Wine gecontroleerd.

**Niet getest:** bouwen en installeren op een echte Mac en op Windows, en een update vanuit de app op die systemen.

## Fase 2: clips uit eigen bestanden

**Af**

- Video toevoegen met een knop of door te slepen, optioneel met een `.srt`-bestand
- Analyse in stappen: voorbereiden, transcriberen, highlights, kadreren, ondertitelen. Gaat na een crash of afsluiten verder bij de laatste afgeronde stap.
- Highlights zonder AI, met Ollama, Anthropic, Gemini of een dienst die met OpenAI overeenkomt
- Editor met ranglijst, live voorbeeld, inkorten op woorden, ondertitels, kader, ongedaan maken en automatisch opslaan
- Export in 9:16, 1:1 en 16:9, op -14 LUFS, met veilige bestandsnamen
- Eerste start en instellingen, in het Nederlands en Engels

**Getest op Linux:** een gesproken video van upload tot geëxporteerde clip met echte spraakherkenning, hervatten na `kill -9` in elke stap, beeld en geluid binnen 80 ms, en ondertitels in de app tegenover de export.

**Niet getest:** macOS, Windows, een echte AI-dienst, een NVIDIA-kaart en Nederlandse spraak van een echte stem.

## Fase 3: Ontdekken

**Af**

- Feed met populaire video's, eigen onderwerpen en gevolgde kanalen, met filters, bewaren en verbergen
- Bijwerken binnen het quotum van YouTube: hooguit 80 automatische zoekacties per dag, 20 voor "Nu bijwerken"
- Gegevens van YouTube verdwijnen of verversen binnen 30 dagen, ook uit reservekopieën en een open venster
- Videopagina met de officiële speler
- Doorwerken in de achtergrond via het systeemvak, met automatisch herstel als de verwerking stopt

**Getest op Linux:** met een nagebootste YouTube, ook over maanden gesimuleerde tijd, rond zomertijd en met een ingestorte verwerking.

**Niet getest:** de echte YouTube-dienst en speler, het systeemvak op macOS en Windows.

## Fase 4: van trend naar clip

**Af**

- Verplichte rechtenkeuze voor elke video, ook voor eigen bestanden en ook via de API
- Video ophalen met yt-dlp volgens hoofdstuk 7.2: na de rechtenkeuze, zonder cookies, en stoppen bij de eerste weigering
- **Bestand kiezen** als YouTube weigert. Dezelfde analyse gaat daarna verder.
- Bevestiging bij grote video's, met geschatte grootte en vrije ruimte
- Bronvermelding: vast bij Creative Commons, zelf in te vullen bij toestemming
- Bronbestanden verdwijnen standaard 14 dagen na het laatste gebruik. Clips, teksten en miniatuur blijven.
- yt-dlp los bijwerken, met hashcontrole, zelftest en terugzetten

**Getest op Linux:** met een nagebootste yt-dlp en YouTube, via de echte routes en schermen. De meegeleverde Python start yt-dlp en Deno.

**Niet getest:** ophalen van de echte YouTube, macOS en Windows.

## Fase 5: publiceren

**Af**

- Koppeling met Postiz, in de cloud of op een eigen server
- Clips klaarzetten voor meerdere kanalen, met een voorstel voor titel, tekst en hashtags, per kanaal aan te passen
- Concept, inplannen of nu plaatsen. "Nu plaatsen" vraagt eerst een bevestiging met de namen van de kanalen.
- Veilige standaard: een concept, en bij YouTube en TikTok alleen voor jezelf zichtbaar
- Controle op lengte, rechten en bronvermelding voordat er iets wordt verstuurd
- Opnieuw proberen zonder dubbele berichten. Is de uitkomst onzeker, dan kijkt de app eerst in Postiz en beslist daarna de gebruiker.
- Kalender met een maand- en weekweergave
- Zonder Postiz blijft elke clip als bestand op te slaan

**Getest op Linux:** met een nagebootste Postiz, van het scherm tot het bericht: concept, inplannen, nu plaatsen, één kanaal dat mislukt, de uurlimiet, een verkeerde sleutel en een verbinding die tijdens het versturen wegvalt.

**Niet getest:** een echt Postiz-account en echte kanalen, macOS en Windows.

## Fase 6: aanpassen

**Af**

- Thema's maken, kopiëren, exporteren en importeren, met direct voorbeeld in de hele app
- Bewaking van het contrast, met de gemeten waarde en een voorgestelde kleur
- Eigen ondertitelstijlen, met een voorbeeld dat dezelfde tekening gebruikt als de editor
- Eén scherm voor updates van de app, yt-dlp en spraakmodellen. Installeren kan niet zolang er iets loopt.
- Foutrapport zonder sleutels, titels, transcripten, bestandsnamen en mappen
- Het instellingenscherm werkt ook in een smal venster

**Getest op Linux:** een thema maken, exporteren, verwijderen en weer importeren, vijandige bestanden, contrast over honderden kleuren, een echte export met een eigen stijl, en yt-dlp bijwerken en terugzetten met een nagebootste PyPI.

**Niet getest:** macOS en Windows, een echte app-update, en bijwerken vanaf de echte PyPI.

## Fase 7: release 1.0

**Af**

- Handleiding in het Nederlands en Engels, met beelden uit de draaiende app
- Privacybeleid in het Nederlands en Engels, nagelopen in de code. De app toont het volledig bij de eerste start en bij **Over**.
- Testplan met stappen en verwacht resultaat voor een echte Mac en een echte Windows-pc
- Overzicht van besluiten en van wat er vóór een openbare release moet gebeuren
- Een test die controleert of elke vette tekst in de handleiding en het testplan letterlijk in de app staat

**Nog niet af**

- **Er is geen release 1.0.** Het versienummer blijft 0.1.0 tot het testplan op beide systemen is afgerond.
- Twee meegeleverde onderdelen sturen gebruiksgegevens naar Google en Microsoft. Dat botst met hoofdstuk 13.3, zie [BESLUITEN.md](BESLUITEN.md#eerst-oplossen-in-de-app).
- De app laat zich installeren vanaf macOS 13, maar de meegeleverde onderdelen zijn gemaakt voor macOS 14 en 15.

**Niet getest:** macOS en Windows. Niemand heeft de handleiding nog gevolgd op een echte computer, en geen jurist heeft het privacybeleid gelezen.

## Wat de eigenaar moet doen

**Nu**

- [ ] Pull requests in volgorde beoordelen en samenvoegen, te beginnen met fase 0
- [ ] Installers laten bouwen: **Actions**, **Desktop installers**, **Run workflow**. Dit kost tegoed, zie [BOUWEN.md](BOUWEN.md#kosten).
- [ ] Beslissen over de telemetrie van MediaPipe, zie [BESLUITEN.md](BESLUITEN.md#eerst-oplossen-in-de-app)

**Testen op een Mac en een Windows-pc**

- [ ] Het [testplan](TESTPLAN.md) helemaal nalopen op beide computers. Daarin zitten ook deze punten, waarvoor jouw accounts of oordeel nodig zijn:
  - een eigen Nederlandse video verwerken, en de transcriptie, clips en het kader beoordelen
  - een YouTube-sleutel maken, een paar dagen kijken of de feed zichzelf bijwerkt, en de speler proberen
  - een eigen YouTube-video ophalen, of **Bestand kiezen** als YouTube weigert
  - een Postiz-account koppelen, een concept versturen en daarna een bericht plaatsen dat alleen jij ziet. Controleer vooraf de prijs van Postiz.
  - een eigen thema en ondertitelstijl maken, en kijken of de kleurkiezer opent
- [ ] Iemand zonder technische kennis de handleiding laten volgen

**Vóór de eerste release**

- [ ] Sleutelpaar voor updates maken en een openbare plek voor releases kiezen, zie [BOUWEN.md](BOUWEN.md#eenmalig-instellen)
- [ ] Een update vanuit de app testen, van de ene naar de volgende versie

**Alleen als anderen de app krijgen**

- [ ] Een contactadres invullen op de gemarkeerde plek in [PRIVACY.md](PRIVACY.md) en [PRIVACY.en.md](PRIVACY.en.md)
- [ ] De overige punten in [BESLUITEN.md](BESLUITEN.md#regelen-voor-een-openbare-release) regelen, zoals yt-dlp, de vraag aan YouTube, ondertekening, merk en een jurist
