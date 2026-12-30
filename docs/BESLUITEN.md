# Besluiten

Bijgewerkt op 30 december 2026. De achtergrond staat in [SPECIFICATION.md, hoofdstuk 15](../SPECIFICATION.md#15-besluiten).

Voor eigen gebruik kun je met deze besluiten verder. **Voor een openbare release moet je eerst de [open punten](#regelen-voor-een-openbare-release) regelen.**

## Genomen besluiten

| Nr. | Besluit | Datum | Genomen door | Reden |
|---|---|---|---|---|
| **B1** | De app haalt een YouTube-video op met yt-dlp, na een rechtenkeuze per video. Dit staat standaard uit. Een eigen bestand kiezen kan altijd. | 30 december 2026 | Eigenaar | Het makkelijkst in gebruik. Bekend en aanvaard: dit botst met de voorwaarden van YouTube, ook bij Creative Commons, en kan de API-toegang kosten `[inference]`. |
| **B2** | De repo is privé. Dit is voorlopig. | 30 december 2026 | Eigenaar | Privé kan later openbaar worden, andersom is lastiger. Voor updates is wel een openbare plek nodig. |
| **B3** | Geen ondertekening door Apple of Microsoft. | 30 december 2026 | Advies uit 15.2 gevolgd, volgens de werkafspraken | Voor eigen gebruik is dit genoeg en het kost niets. Gevolg: beide systemen waarschuwen bij de eerste start. Een deel van de Windows 11-pc's houdt de app helemaal tegen, zie [hoofdstuk 4.3](../SPECIFICATION.md#43-ondertekening). |
| **B4** | Postiz Cloud is de standaardkeuze. Een eigen server kan ook. | 30 december 2026 | Advies uit 15.2 gevolgd, volgens de werkafspraken | Met een eigen server heb je eigen apps bij TikTok en Google nodig. Zolang TikTok die niet heeft gecontroleerd, blijven berichten privé. |
| **B5** | De naam is TrendKnip. | 30 december 2026 | Eigenaar | Zoeken op naam gaf geen GitHub-repo's. Domeinen en merken zijn niet gecontroleerd. |

**B3 en B4 kun je nog wijzigen.** B3 kost geld zodra je wel ondertekent. B4 is een instelling in de app, dus iedere gebruiker kan zelf kiezen. Een abonnement op Postiz sluit je zelf af. Bekijk eerst de prijs.

### Andere keuzes

| Keuze | Datum | Reden |
|---|---|---|
| Een eigen app op een kleine basis, in plaats van AutoClip Desktop gebruiken of forken | 30 december 2026 | Overzichtelijk en volledig aanpasbaar. Zie [hoofdstuk 1.1](../SPECIFICATION.md#11-bestaande-alternatieven). |
| De code valt onder de MIT-licentie | 30 december 2026 | Zo stond het als voorstel in de README. De overgenomen code is ook MIT. |

## Regelen voor een openbare release

Openbaar betekent: zodra iemand buiten je eigen huishouden of bedrijf de app kan downloaden `[inference]`.

### Eerst oplossen in de app

| | Punt | Waarom | Wat je doet |
|---|---|---|---|
| ☐ | **Telemetrie van meegeleverde onderdelen** | De specificatie eist "geen telemetrie" (13.3). MediaPipe 1.5.0 stuurt gebruiksgegevens naar Google. Dat is op 30 december 2026 gemeten op Linux: na het zoeken van gezichten maakte het verbinding met `play.googleapis.com`. Google [vraagt van de maker van de app](https://developers.google.com/edge/mediapipe/solutions/privacy) om toestemming van gebruikers te regelen en [wil geen schakelaar toevoegen](https://github.com/google-ai-edge/mediapipe/issues/6291). ONNX Runtime 1.32.0 heeft telemetrie naar Microsoft standaard aan. Versturen is daarbij niet gezien, wel het aanmaken van de verzendwachtrij en een kenmerk. | ONNX Runtime: zet `ORT_DISABLE_TELEMETRY=1` bij het starten van de backend. MediaPipe: kies een versie zonder telemetrie, een eigen build, een ander onderdeel of toestemming vragen. Pas daarna het privacybeleid in beide talen aan. |
| ☐ | **Laagste versie van macOS** | De app laat zich installeren vanaf macOS 13. De vastgezette onderdelen zijn gemaakt voor macOS 14 (onnxruntime, av) en 15 (opencv). Op een oudere Mac start de verwerking waarschijnlijk niet `[inference]`. De handleiding noemt daarom macOS 15. | Zet het minimum in de app op 15, of kies oudere versies van deze onderdelen. |

### Moet klaar zijn

| | Punt | Waarom | Wat je doet |
|---|---|---|---|
| ☐ | **yt-dlp heroverwegen (B1)** | YouTube verbiedt API-clients om [zonder schriftelijke goedkeuring video's te downloaden](https://developers.google.com/youtube/terms/developer-policies) (III.E.1). Je mag anderen daar ook niet toe aanzetten of in staat stellen. Bij een openbare app raakt dit alle gebruikers. | Kies: module verwijderen, of goedkeuring vragen aan YouTube. Advies `[inference]`: verwijder de module uit de openbare versie. Een bestand kiezen blijft dan werken. |
| ☐ | **"Eén project per client" navragen bij YouTube** | De regels eisen [precies één API-project per API-client](https://developers.google.com/youtube/terms/developer-policies) (III.D.1). Bij TrendKnip maakt elke gebruiker een eigen project en sleutel. Letterlijk gelezen past dat niet `[inference]`. Eén gedeelde sleutel mag ook niet in een open-sourceproject staan. | Leg de opzet schriftelijk voor aan YouTube en bewaar het antwoord. |
| ☐ | **Openbare plek voor updates (B2)** | De app haalt updates op zonder in te loggen. Dat kan niet uit een privérepo. | Maak een aparte openbare repo voor releases, of maak deze repo openbaar. Zie [BOUWEN.md](BOUWEN.md#eenmalig-instellen). Openbaar maken is niet echt terug te draaien: anderen kunnen dan al een kopie hebben. |
| ☐ | **Sleutelpaar voor updates** | Zonder geldige handtekening installeert de app geen update. Raak je de sleutel kwijt, dan krijgen bestaande gebruikers geen updates meer `[inference]`. | Maak het sleutelpaar en bewaar een reservekopie in je wachtwoordkluis. |
| ☐ | **Ondertekening (B3)** | Anderen vertrouwen een app met waarschuwingen terecht minder. Een deel van de Windows 11-pc's houdt de app helemaal tegen. | Mac: Apple Developer Program, $99 per jaar. Windows: vergelijk de opties in [hoofdstuk 4.3](../SPECIFICATION.md#43-ondertekening). Dit kost geld, dus de eigenaar beslist. |
| ☐ | **Merk en domein controleren (B5)** | Alleen de naam op GitHub is bekeken. Een bestaand merk kan je dwingen de naam te wijzigen. | Zoek de naam op in de merkenregisters van de landen waar je de app aanbiedt, zoals het BOIP en EUIPO, en kijk of het domein vrij is. Vraag bij een treffer een merkenadviseur. |
| ☐ | **Privacybeleid laten controleren** | De tekst is niet door een jurist bekeken. Twee uitspraken zijn een eigen conclusie `[inference]`: dat de makers geen gegevens ontvangen, omdat er geen server is, en dat beeld en geluid van herkenbare mensen ook zonder identificatie persoonsgegevens kunnen zijn. | Laat [PRIVACY.md](PRIVACY.md) en [PRIVACY.en.md](PRIVACY.en.md) toetsen. |
| ☐ | **Contactadres voor privacy** | Gebruikers moeten ergens terechtkunnen met een vraag of klacht. YouTube eist een contactadres zodra de app accountgegevens gebruikt (III.A.2). Dat doet de app nu niet. | Vul het adres in op de gemarkeerde plek onderaan beide bestanden. Gebruik liever geen privéadres. |
| ☐ | **Plek voor updates in het privacybeleid** | Het beleid noemt GitHub. | Pas dit aan als je een andere plek kiest. |
| ☐ | **Bewaartermijn van YouTube-gegevens** | De regels noemen 30 dagen (III.E.4). De app vernieuwt of wist gegevens op tijd, ook in reservekopieën. Alleen een project houdt de titel en link langer. | Laat toetsen of dat mag. |
| ☐ | **Testplan afronden** | macOS en Windows zijn tijdens de bouw niet op echte computers getest. | Loop [TESTPLAN.md](TESTPLAN.md) helemaal na op een Mac en een Windows-pc. |

### Later opnieuw bekijken

| Wanneer | Punt |
|---|---|
| Vóór 12 oktober 2027 | Blijft Windows 10 ondersteund? Dan stoppen de verlengde beveiligingsupdates voor consumenten. Zie [hoofdstuk 4.1](../SPECIFICATION.md#41-ondersteunde-systemen). |
| Bij elke release | Zijn de regels en prijzen van YouTube, Postiz, TikTok, Apple en Microsoft veranderd? |
| Als Postiz Cloud niet bevalt | Is een eigen server (B4) de moeite waard, met eigen apps bij TikTok en Google? |

## Een besluit toevoegen

Zet het besluit in de tabel met een nummer, datum en reden. Verandert daardoor de specificatie, pas die dan in dezelfde pull request aan.
