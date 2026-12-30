# Privacybeleid van TrendKnip

Versie van 30 december 2026. [English version](PRIVACY.en.md)

> Dit is geen juridisch advies. Een jurist heeft deze tekst niet gecontroleerd. Laat dat doen voordat je TrendKnip openbaar aanbiedt.

## Kort

- TrendKnip draait op je eigen computer. Er is geen TrendKnip-account en geen TrendKnip-server.
- De app houdt niet bij wat je doet. Er is geen telemetrie en de app verstuurt nooit vanzelf een foutrapport.
- Je video's blijven op je computer, tot je een clip via Postiz verstuurt.
- Kies je een AI-dienst, dan gaat de tekst van wat er wordt gezegd naar die dienst. Beeld en geluid gaan niet mee.
- De app zoekt gezichten om mensen in beeld te houden. Hij herkent niet wie iemand is.

## TrendKnip gebruikt YouTube

TrendKnip gebruikt de **YouTube API Services** om video's te tonen onder **Ontdekken**. Door TrendKnip te gebruiken ga je akkoord met de [servicevoorwaarden van YouTube](https://www.youtube.com/t/terms). Hoe Google met gegevens omgaat, staat in het [privacybeleid van Google](https://policies.google.com/privacy).

De app vraagt geen toegang tot je Google- of YouTube-account. Hij gebruikt alleen de sleutel die je zelf maakt en ziet dus geen privégegevens uit dat account.

## Wat er op je computer staat

| Wat | Waarvoor | Hoelang |
|---|---|---|
| Kopieën van je video's | Clips maken | Standaard tot 14 dagen na je laatste export van die video. Exporteer je niets, dan tot je het project verwijdert. Je kunt dit wijzigen bij **Instellingen**, **Importeren**. |
| Transcript, clips, titels en posities van het kader | Bewerken | Tot je het project verwijdert |
| Geëxporteerde clips | Voor jou | Tot je ze zelf verwijdert |
| Je keuze per video: welk recht je hebt, je notitie en de bronvermelding | Terugzien waarom je de video mocht gebruiken | Tot je het project verwijdert |
| Berichten voor Postiz: tekst, kanaal, tijdstip, status en wat je zelf toevoegt aan materiaal van anderen | Kalender, en dubbele berichten voorkomen | Tot je het bericht verwijdert |
| Gegevens van YouTube over video's en kanalen | Ontdekken | Hooguit 30 dagen zonder vernieuwing, zie [hieronder](#gegevens-van-youtube) |
| Instellingen, thema's, spraakmodellen | De app laten werken | Tot je ze verwijdert |
| Logbestanden | Fouten vinden | De nieuwste vervangen de oudste, samen hooguit ongeveer 8 MB |
| Reservekopieën van de database | Herstel als een update misgaat | De laatste vijf |

Dit staat in één map:

- **Mac:** `~/Library/Application Support/TrendKnip`
- **Windows:** `%APPDATA%\TrendKnip`

Exporteer je naar een andere map, dan staan je clips daar. Het venster van de app bewaart daarnaast kleine gegevens in een eigen map, zoals het volume en de kleuren van je thema. Ook de YouTube-speler kan daar iets opslaan.

De app schrijft geen sleutels, transcripten of titels in de logbestanden. Een filter haalt sleutels weg die toch in een foutmelding staan.

## Waar je sleutels staan

Je sleutels staan in de beveiligde opslag van je computer: **Sleutelhanger** op een Mac, **Referentiebeheer** in Windows. Lukt dat niet, dan meldt de app dat en bewaart hij de sleutel niet. Een bewaarde sleutel laat de app nooit meer zien. Elke sleutel gaat alleen naar de dienst waar hij bij hoort.

## Welke dienst wat krijgt

Elke dienst waarmee de app verbinding maakt, ziet je IP-adres. In de tabel staat wat er nog meer naartoe gaat.

| Dienst | Wanneer | Wat |
|---|---|---|
| **YouTube Data API** (Google) | Alleen met een YouTube-sleutel. Bij het testen van je sleutel, bij het bijwerken van Ontdekken en bij het toevoegen van een kanaal. | Je sleutel, land, taal, categorie, je onderwerpen en de kanalen die je volgt. Ook de video's die je bewaart en de kanalen die je verbergt, om die gegevens te vernieuwen. |
| **Miniaturen van YouTube** (Google, `i.ytimg.com`) | Als er video's onder Ontdekken in beeld komen | Welke miniaturen de app laadt |
| **YouTube-speler** (Google, `youtube-nocookie.com`) | Als je de pagina van een video opent | Welke video je opent, je taal en dat je TrendKnip gebruikt. Speel je de video af, dan verzamelt YouTube ook gegevens over het kijken. YouTube kan advertenties tonen en gegevens in het venster opslaan, bijvoorbeeld met cookies. |
| **YouTube, via yt-dlp** | Alleen als je **Video's ophalen met yt-dlp** aanzet, een recht kiest en op **Highlights zoeken** klikt | Welke video je ophaalt. Je sleutel en je Google-account gaan niet mee. |
| **AI-dienst**: [Anthropic](https://www.anthropic.com/legal/privacy), [OpenAI](https://openai.com/policies/privacy-policy/), [Google](https://policies.google.com/privacy) of een andere dienst waarvan jij het adres invult | De tekst gaat pas mee als je die dienst hebt gekozen, de melding hebt bevestigd en een analyse start. Heb je een sleutel bewaard, dan vraagt de app ook de lijst met modellen op. | Je sleutel, de tekst van het transcript, je eigen wensen en de gewenste lengte en het aantal clips. Geen beeld, geluid of titel van de video. |
| **Ollama** | Als je dit kiest | Hetzelfde als bij een AI-dienst, maar dan naar het programma Ollama op je eigen computer. Let op: Ollama biedt ook [modellen in de cloud](https://docs.ollama.com/faq). Kies je zo'n model of vul je het adres van een andere computer in, dan verlaat de tekst je computer wel. |
| [**Hugging Face**](https://huggingface.co/privacy) | Als je een spraakmodel downloadt, of als dat nog ontbreekt bij een analyse | Welk model je downloadt |
| **Google-opslag** (`storage.googleapis.com`) | Als de app het model downloadt dat gezichten vindt | Welk bestand je downloadt |
| [**PyPI**](https://policies.python.org/pypi.org/Privacy-Notice/) | Alleen als ophalen met yt-dlp aanstaat: bij het controleren en bijwerken van yt-dlp, automatisch hooguit één keer per dag | Welke versie de app opvraagt |
| [**Postiz**](https://postiz.com/privacy-policy) of je eigen Postiz-server | Bij het testen van de verbinding, het ophalen van kanalen, het versturen van berichten en het verversen van de kalender | Je sleutel, de clip, tekst, titel, tijdstip en kanaalinstellingen, en een herkenningscode per bericht. De app haalt ook de status op van berichten in Postiz. Postiz stuurt je bericht door naar het kanaal dat je kiest, zoals TikTok of YouTube. |
| [**GitHub**](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) | Bij het zoeken naar een nieuwe versie van TrendKnip: bij het starten en daarna dagelijks. Je kunt dit uitzetten. | Welk bestand de app opvraagt |

<!-- controleren: de updateplek ligt nog niet vast (besluit B2). Klopt "GitHub" niet meer, pas dit dan aan in beide talen. -->

Klik je in de app op een link, dan opent die in je eigen browser. Daar gelden de regels van die website. Tijdens de installatie kan Windows een onderdeel van Microsoft downloaden, WebView2, als dat nog ontbreekt.

De makers van TrendKnip krijgen niets van deze gegevens `[inference]`. Er is namelijk geen TrendKnip-server.

## Gegevens van YouTube

- De app vernieuwt gegevens van YouTube, of verwijdert ze als dat binnen 30 dagen niet is gelukt.
- Een project dat je van een YouTube-video maakt, houdt de titel, de link, je rechtenkeuze en de bronvermelding, tot je het project verwijdert.
- Je eigen keuzes, zoals welke video je hebt verborgen, blijven staan met alleen het nummer van de video of het kanaal.
- **Uitzondering:** in een reservekopie van de database kunnen oudere gegevens van YouTube staan. Zo'n kopie ontstaat alleen als een nieuwe versie van de app de database aanpast.

<!-- controleren: reservekopieën bewaren YouTube-gegevens langer dan 30 dagen en "Alle YouTube-gegevens wissen" slaat ze over. Wordt dat opgelost, haal deze uitzondering dan weg in beide talen. -->

## Gezichten, stemmen en toestemming

- **Gezichten:** een model op je computer zoekt waar een gezicht en de mond zijn. De app gebruikt dat alleen om het kader te kiezen. Hij maakt geen profiel van een gezicht, vergelijkt geen gezichten en zoekt geen naam bij een persoon.
- **Stemmen:** de app zet spraak op je computer om in tekst. Hij herkent geen sprekers.

**Jij bent verantwoordelijk voor de toestemming van mensen die herkenbaar in beeld of te horen zijn.** Regel die voordat je opneemt, verwerkt of publiceert.

Let extra op in deze gebieden:

- **Illinois (VS)** heeft een aparte wet voor [biometrische gegevens](https://ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004), waaronder scans van de vorm van een gezicht. Er geldt ook een [wet voor het opnemen van privégesprekken](https://www.ilga.gov/Documents/legislation/ilcs/documents/072000050K14-2.htm), waarbij toestemming van alle deelnemers nodig kan zijn.
- **De EU** beschermt biometrische gegevens extra als ze dienen om iemand te identificeren ([artikel 9 AVG](https://gdpr-info.eu/art-9-gdpr/)). Beeld en geluid van herkenbare mensen kunnen ook zonder identificatie persoonsgegevens zijn `[inference]`.

Of deze wetten voor jouw video gelden, hangt af van je situatie. Vraag bij twijfel een jurist.

## Gegevens verwijderen

| Wat | Hoe |
|---|---|
| Een project | **Projecten**, **Verwijderen**. Geëxporteerde clips blijven staan. |
| Gegevens van YouTube | **Instellingen**, **Trends**, **Alle YouTube-gegevens wissen**. Dit wist de lijst, bewaarde en verborgen video's en gevolgde kanalen. Je onderwerpen en projecten blijven staan. Aan YouTube zelf verandert niets. |
| Een sleutel | **Instellingen**, bij de dienst, **Verwijderen**. Trek hem daarna ook in bij de dienst zelf. Voor YouTube doe je dat in [Google Cloud](https://console.cloud.google.com/apis/credentials). |
| Een spraakmodel | **Instellingen**, **Transcriptie**, **Verwijderen** |
| Alles | Volg [TrendKnip verwijderen](HANDLEIDING.md#trendknip-verwijderen) in de handleiding |

<!-- controleren: de knop "Alle YouTube-gegevens wissen" staat nog niet in de instellingen (naam uit specificatie 13.3, route DELETE /discover/data). Klopt ook de plek onder Trends? -->

TrendKnip gebruikt geen toestemming van je Google-account. Je vindt de app dus niet op de [Google-pagina met gekoppelde apps](https://security.google.com/settings/security/permissions).

Wat je naar een AI-dienst, Postiz of een kanaal hebt gestuurd, verwijder je daar zelf. Daar gelden hun eigen regels.

## Foutrapport

Met **Foutrapport maken** slaat de app een tekstbestand op. Daarin staan versies, je systeem, instellingen en meldingen. Sleutels, transcripten, titels en mapnamen blijven weg. Lees het bestand voordat je het deelt. De app verstuurt het niet.

## Wijzigingen en vragen

Verandert de app wat hij opslaat of verstuurt, dan wijzigt deze tekst mee. De datum staat bovenaan.

Er is nog geen contactadres voor vragen over privacy. Dat moet er staan voordat TrendKnip openbaar wordt.

<!-- controleren: contactgegevens invullen vóór een openbare release, zie BESLUITEN.md -->
