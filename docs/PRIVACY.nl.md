# Privacybeleid van TrendKnip

Versie van 31 december 2026. De [Engelse versie](PRIVACY.md) is de hoofdversie.

> Dit is geen juridisch advies. Een jurist heeft deze tekst niet gecontroleerd.

## Kort

- TrendKnip draait op je eigen computer. Er is geen TrendKnip-account en geen TrendKnip-server.
- TrendKnip houdt niet bij wat je doet en verstuurt nooit vanzelf een foutrapport.
- Ook de onderdelen van andere makers in de app sturen geen gebruiksgegevens. Zie [Onderdelen van andere makers](#onderdelen-van-andere-makers).
- Je video's blijven op je computer, tot je een clip via Postiz verstuurt.
- Kies je een AI-dienst, dan gaat de tekst van wat er wordt gezegd naar die dienst, met wat je invulde over je kanaal en je wensen. Geluid gaat niet mee, en beeld alleen van de voorbeelden die je bij Inspiratie geeft, nadat je dat apart goedkeurde.
- Bij een video uit een opdracht gaan je opdracht, je wensen, de namen van je figuren en de verhalen van de andere video's van die opdracht naar de AI die je koos. De stem van je systeem leest het verhaal voor op je eigen computer. Kies je een stem van ElevenLabs of Google, dan gaan de zinnen naar dat bedrijf, nadat je akkoord ging met de kosten. Beschrijf je een stem, dan gaat ook je beschrijving daarheen, en naar ElevenLabs de eerste zinnen van je verhaal, voor het voorbeeld.
- De app zoekt gezichten om mensen in beeld te houden. Hij herkent niet wie iemand is.

## TrendKnip gebruikt YouTube

TrendKnip gebruikt de **YouTube API Services** om video's te tonen onder **Ontdekken**. Door TrendKnip te gebruiken ga je akkoord met de [servicevoorwaarden van YouTube](https://www.youtube.com/t/terms). Hoe Google met gegevens omgaat, staat in het [privacybeleid van Google](https://policies.google.com/privacy).

De app vraagt geen toegang tot je Google- of YouTube-account. Hij gebruikt alleen de sleutel die je zelf maakt en ziet dus geen privégegevens uit dat account.

## Wat er op je computer staat

| Wat | Waarvoor | Hoelang |
|---|---|---|
| Kopieën van je video's | Clips maken | Tot je het project verwijdert. Heb je een clip geëxporteerd, dan verwijdert de app de kopie eerder: als je de video 14 dagen niet hebt gebruikt. De video kiezen of ophalen, een analyse en een export tellen als gebruik. Je kunt dit wijzigen bij **Instellingen**, **Importeren**. |
| Transcript, clips, titels en posities van het kader | Bewerken | Tot je het project verwijdert |
| Geëxporteerde clips | Voor jou | Tot je ze zelf verwijdert |
| Opdrachten, verhalen, stemmen en beelden van video’s uit een opdracht | De video maken en weer veranderen | Tot je de opdracht verwijdert. Het project met de clips blijft dan staan |
| Opnamen van je eigen stem, en de tekst van wat je zegt | In een clip zetten, met ondertitels | Tot je het project verwijdert. Een opname die in geen enkele clip zit, verdwijnt bij de volgende start van de app, zodra die een dag oud is. |
| Een kopie van je logo | In je clips zetten | Tot je het weghaalt of vervangt |
| Je keuze per video: welk recht je hebt, je notitie, de bronvermelding en wat je zelf toevoegt | Terugzien waarom je de video mocht gebruiken | Tot je het project verwijdert |
| Berichten, ook die waarvan je zegt dat je ze zelf plaatste: tekst, kanaal, tijdstip, status en wat je zelf toevoegt aan materiaal van anderen | Kalender, en dubbele berichten voorkomen | Tot je het bericht verwijdert |
| Teksten die je aanpast om een clip zelf te plaatsen | Ze opnieuw kopiëren | Tot je het voorstel terugzet of het project verwijdert |
| Cijfers uit YouTube Studio die je zelf invult, en hoe de clip was | Je eigen clips vergelijken | Tot je de velden leegmaakt of het project verwijdert |
| Gegevens van YouTube over video's en kanalen | Ontdekken | Hooguit 30 dagen zonder vernieuwing, zie [hieronder](#gegevens-van-youtube) |
| Links die je plakt, met titel, maker, lengte en licentie | Laten zien waar een link naartoe gaat, en er een project van maken | Een dag als je er geen project van maakt. Anders houdt het project de titel, link, je rechtenkeuze en de bronvermelding tot je het verwijdert, en de rest hooguit 30 dagen. Nooit in een reservekopie. |
| Video's uit een opdracht: je opdracht, de verhalen en waar je eigen opnames staan. De opnames zelf worden niet gekopieerd. | De video's maken en later wijzigen | Tot je ze verwijdert |
| Gratis video's van Pexels en Pixabay | Ze opnieuw gebruiken zonder ze weer op te halen | 30 dagen zonder gebruik, en hooguit 3 GB. Antwoorden op zoekopdrachten een dag. |
| Video's die een AI voor je maakte | Je hebt ervoor betaald, dus de app vraagt ze niet opnieuw | 180 dagen zonder gebruik |
| Plaatjes die een AI voor je maakte | Je hebt ervoor betaald, dus de app vraagt ze niet opnieuw | 180 dagen zonder gebruik |
| Instellingen, thema's, spraakmodellen | De app laten werken | Tot je ze verwijdert |
| Logbestanden | Fouten vinden | De nieuwste vervangen de oudste, samen hooguit ongeveer 8 MB |
| Reservekopieën van de database | Herstel als een update misgaat. Je projecten, keuzes en berichten staan erin. | De laatste vijf. Een project dat je verwijdert, verdwijnt ook uit de reservekopieën. Een bericht dat je verwijdert, kan in een reservekopie blijven staan tot nieuwere die vervangen. |

Dit staat in één map:

- **Mac:** `~/Library/Application Support/TrendKnip`
- **Windows:** `%APPDATA%\TrendKnip`

Exporteer je naar een andere map, dan staan je clips daar. Het venster van de app bewaart daarnaast kleine gegevens in een eigen map, zoals het volume en de kleuren van je thema. Ook de YouTube-speler kan daar iets opslaan.

De app schrijft geen sleutels, transcripten of titels in de logbestanden. Een filter haalt sleutels, namen van bestanden en mappen en de tekst van onverwachte fouten weg die er toch in zouden komen.

## Waar je sleutels staan

Je sleutels staan in de beveiligde opslag van je computer: **Sleutelhanger** op een Mac, **Referentiebeheer** in Windows. Lukt dat niet, dan meldt de app dat en bewaart hij de sleutel niet. Een bewaarde sleutel laat de app nooit meer zien. Elke sleutel gaat alleen naar de server waarvoor je hem hebt ingevuld. Vul je een ander adres in, dan stuurt de app de bewaarde sleutel daar niet heen. Hij vraagt dan om een nieuwe. Lukt het verwijderen van een sleutel niet, dan meldt de app dat.

## Welke dienst wat krijgt

Elke dienst waarmee de app verbinding maakt, ziet je IP-adres. In de tabel staat wat er nog meer naartoe gaat.

| Dienst | Wanneer | Wat |
|---|---|---|
| **YouTube Data API** (Google) | Alleen met een YouTube-sleutel. Bij het testen van je sleutel, bij het bijwerken van Ontdekken, bij het toevoegen van een kanaal en voor de lijsten met landen en categorieën. | Je sleutel, het land, de taal, categorie, je onderwerpen en de kanalen die je volgt. Ook de video's die je bewaart en de kanalen die je verbergt, om die gegevens te vernieuwen. |
| **Miniaturen van YouTube** (Google, `i.ytimg.com`) | Als er video's onder Ontdekken in beeld komen | Welke miniaturen de app laadt |
| **YouTube-speler** (Google, `youtube-nocookie.com`) | Als je de pagina van een video opent | Welke video je opent, je taal en dat je TrendKnip gebruikt. Speel je de video af, dan verzamelt YouTube ook gegevens over het kijken. YouTube kan advertenties tonen en gegevens in het venster opslaan, bijvoorbeeld met cookies. |
| **YouTube, via yt-dlp** | Alleen als je **Video's ophalen met yt-dlp** aanzet. Als je een YouTube-link opzoekt die Ontdekken niet kent, en als je een recht hebt gekozen en op **Highlights zoeken** klikt | Welke video je opzoekt of ophaalt. Je sleutel en je Google-account gaan niet mee. |
| **De website van een link die je plakt** | Alleen als je **Video's ophalen met yt-dlp** aanzet. Als je de link opzoekt, en als je een recht hebt gekozen en op **Highlights zoeken** klikt | Het adres dat je hebt geplakt en welke video je ophaalt. De app maakt zelf verbinding met die website en met de servers waar de video vandaan komt. Die kunnen van anderen zijn. De app stuurt geen cookies uit je browser en geen inloggegevens mee. De privacyregels van die website gelden. |
| **ElevenLabs** ([privacybeleid](https://elevenlabs.io/privacy-policy)) | Heb je een sleutel bewaard: als je de lijst met stemmen opent, een voorbeeld beluistert, of een verhaal laat voorlezen door een van die stemmen | Je sleutel, wat je zoekt in de lijst, de zinnen van het verhaal, en de beschrijving en naam van een stem die je daar laat maken |
| **AI-dienst**: [Anthropic](https://www.anthropic.com/legal/privacy), [OpenAI](https://openai.com/policies/privacy-policy/), [Google](https://policies.google.com/privacy) of een andere dienst waarvan jij het adres invult | De tekst gaat pas mee als je die dienst hebt gekozen, de melding voor die server hebt bevestigd en een analyse start. Heb je een sleutel voor die dienst bewaard, of staat het adres in je eigen netwerk, dan vraagt de app ook de lijst met modellen op. | Je sleutel, de tekst van het transcript, waar je kanaal over gaat, je eigen wensen en de gewenste lengte en het aantal clips. Geen geluid of titel van de video. Bij een voorbeeld onder Inspiratie: één kleine afbeelding met hooguit vier momenten eruit, en alleen als je goedkeurde dat beelden naar deze server gaan. Mensen kunnen daarop herkenbaar zijn. |
| **OpenAI of Google, voor plaatjes van een AI** | Alleen als je plaatjes van een AI toestaat voor een video uit een opdracht, een sleutel van die dienst hebt en akkoord ging met de kosten | Je sleutel, en per scène de beschrijving van het plaatje, de kleuren en hoe de hoofdpersoon eruitziet. Niet wat er wordt gezegd, je opdracht of de naam van een figuur. |
| **Google, voor video van een AI** | Alleen als je video van een AI kiest voor een video uit een opdracht, een sleutel voor Google Gemini hebt en akkoord ging met de kosten | Je sleutel, en per scène de beschrijving van het beeld, het licht en een verzonnen persoon. Niet wat er wordt gezegd, je opdracht of de naam van je bedrijf. |
| [**Pexels**](https://www.pexels.com/privacy-policy/) en [**Pixabay**](https://pixabay.com/service/privacy/) | Alleen met een sleutel van die website, en als je die toestaat als bron van beeld voor een video uit een opdracht | Je sleutel, hooguit vijf woorden over elk beeld, en welke video de app ophaalt. Niet het verhaal, je opdracht of je eigen opnames. |
| **Ollama** | Als je dit kiest | Hetzelfde als bij een AI-dienst, maar dan naar het programma Ollama op je eigen computer. Ollama biedt ook [modellen in de cloud](https://docs.ollama.com/faq). TrendKnip gebruikt die niet. Vul je het adres van een andere computer in, dan gaat de tekst daarheen. De app waarschuwt je eerst, ook als die computer in je eigen netwerk staat. |
| **De website van een link bij Inspiratie** | Als je de link toevoegt. Niet bij YouTube: van een YouTube-link opent de app alleen de speler | Het adres. De app haalt de pagina op en de afbeelding die de pagina voor voorbeelden aanbiedt, zonder cookies of inloggegevens |
| [**Hugging Face**](https://huggingface.co/privacy) | Als je een spraakmodel downloadt, of als dat nog ontbreekt bij een analyse | Welk model je downloadt |
| **Google-opslag** (`storage.googleapis.com`) | Als de app het model downloadt dat gezichten vindt | Welk bestand je downloadt |
| [**PyPI**](https://policies.python.org/pypi.org/Privacy-Notice/) | Alleen als ophalen met yt-dlp aanstaat: bij het controleren en bijwerken van yt-dlp, automatisch hooguit één keer per dag. Je kunt het automatisch controleren uitzetten. | Welke versie de app opvraagt |
| [**Postiz**](https://postiz.com/privacy-policy) of je eigen Postiz-server | Bij het testen van de verbinding, het ophalen van kanalen, het versturen van berichten en het verversen van de kalender | Je sleutel, de clip, tekst, titel, tijdstip en kanaalinstellingen, en een herkenningscode per bericht. De app haalt ook de status op van berichten in Postiz. Postiz stuurt je bericht door naar het kanaal dat je kiest, zoals TikTok of YouTube. |
| **Updates van TrendKnip**, via [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) | Bij het starten en daarna dagelijks, en als je zelf controleert. Je kunt het automatisch controleren uitzetten. Meldt de app dat updates niet zijn ingesteld, dan maakt hij deze verbinding niet. | Welk bestand de app opvraagt |

Klik je in de app op een link, dan opent die in je eigen browser. Daar gelden de regels van die website. Tijdens de installatie kan Windows een onderdeel van Microsoft downloaden, WebView2, als dat nog ontbreekt.

De makers van TrendKnip krijgen niets van deze gegevens.

### Onderdelen van andere makers

De onderdelen in de app versturen geen gebruiksgegevens. Eén ervan, ONNX Runtime van Microsoft, doet dat standaard wel. Daarom zet TrendKnip dat bij elke start uit. De app zoekt gezichten op je eigen computer, alleen om het kader te kiezen. Hij herkent niet wie iemand is.

## Gegevens van YouTube

- De app vernieuwt gegevens van YouTube, of verwijdert ze als dat binnen 30 dagen niet is gelukt.
- Een project dat je van een YouTube-video maakt, houdt de titel, de link, je rechtenkeuze en de bronvermelding, tot je het project verwijdert. In de bronvermelding kan de naam van het kanaal staan. Het project toont het kanaal alleen zolang Ontdekken de video kent, of hooguit 30 dagen als je een link hebt geplakt.
- Je eigen keuzes, zoals welke video je hebt verborgen, blijven staan met alleen het nummer van de video of het kanaal.
- In de reservekopieën van de database staan deze gegevens niet, behalve wat een project houdt.

## Gezichten, stemmen en toestemming

- **Gezichten:** een model op je computer zoekt waar een gezicht en de mond zijn. De app gebruikt dat alleen om het kader te kiezen. Hij maakt geen profiel van een gezicht, vergelijkt geen gezichten en zoekt geen naam bij een persoon.
- **Stemmen:** de app zet spraak op je computer om in tekst. Hij herkent geen sprekers.
- **Je eigen stem:** je kunt jezelf opnemen voor een clip. De microfoon staat alleen aan tussen **Opnemen** en **Stoppen en bewaren** of **Annuleren**, en de app laat dat zien. De opname en de tekst ervan blijven op je computer. Je stem verlaat je computer alleen in een clip die je exporteert en deelt. Neem alleen jezelf op, of iemand die dat goed vindt.

**Jij bent verantwoordelijk voor de toestemming van mensen die herkenbaar in beeld of te horen zijn.** Regel die voordat je opneemt, verwerkt of publiceert.

Let extra op in deze gebieden:

- **Illinois (VS)** heeft een aparte wet voor [biometrische gegevens](https://ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004), waaronder scans van de vorm van een gezicht. Daar geldt ook een [wet voor het opnemen van privégesprekken](https://www.ilga.gov/Documents/legislation/ilcs/documents/072000050K14-2.htm), waarbij toestemming van alle deelnemers nodig kan zijn.
- **De EU** beschermt biometrische gegevens extra als ze dienen om iemand te identificeren ([artikel 9 AVG](https://gdpr-info.eu/art-9-gdpr/)). Beeld en geluid van herkenbare mensen kunnen ook zonder identificatie persoonsgegevens zijn.

Of deze wetten voor jouw video gelden, hangt af van je situatie. Vraag bij twijfel een jurist.

## Gegevens verwijderen

| Wat | Hoe |
|---|---|
| Een project | **Projecten**, **Verwijderen**. Dit wist de kopie van de video, het transcript, de clips, de cijfers die je hebt ingevuld, opnamen van je stem en je rechtenkeuze, ook uit de reservekopieën. Geëxporteerde clips en berichten voor Postiz blijven staan. |
| Gegevens van YouTube | **Instellingen**, **Trends**, **Alle YouTube-gegevens wissen**. Dit wist de lijst, bewaarde en verborgen video's, gevolgde en verborgen kanalen en de kanaalnaam in je projecten, ook uit de reservekopieën. Je onderwerpen, sleutel en projecten blijven staan, met de titel, link en bronvermelding. Aan YouTube zelf verandert niets. |
| Een sleutel | **Instellingen**, bij de dienst, **Verwijderen**. Trek hem daarna ook in bij de dienst zelf. Voor YouTube doe je dat in [Google Cloud](https://console.cloud.google.com/apis/credentials). |
| Een spraakmodel | **Instellingen**, **Transcriptie**, **Verwijderen** |
| Een bericht voor Postiz | **Publiceren**, bij het bericht, **Verwijderen** |
| Logbestanden | Ze staan in de map `logs` in de map van TrendKnip. Sluit de app af voordat je ze verwijdert. |
| Alles | Zie [Alles verwijderen](#alles-verwijderen) |

### Alles verwijderen

Verwijder je alleen de app, dan blijven je gegevens op je computer staan. Doe dit in deze volgorde:

- **Clips:** zet clips die je wilt houden in een andere map. Heb je geen eigen map gekozen, dan staan ze in de map `exports` in de map van TrendKnip.
- **Sleutels:** open **Instellingen** en klik bij elke sleutel op **Verwijderen**: de YouTube-sleutel, de AI-diensten en Postiz. Trek de sleutels daarna ook in op de websites waar je ze hebt gemaakt.
- **Afsluiten:** sluit TrendKnip af. Staat het pictogram nog in de menubalk of het systeemvak, kies daar dan **TrendKnip afsluiten**.

**Op een Mac**

- Sleep TrendKnip uit de map Programma's naar de prullenmand.
- Open Finder, kies "Ga", "Ga naar map" en vul in: `~/Library/Application Support`. Gooi daar de map `TrendKnip` weg.
- Doe hetzelfde bij `~/Library/WebKit` en `~/Library/Caches`. Zie je daar een map `app.trendknip.desktop`, gooi die dan weg.
- Leeg de prullenmand.
- Een sleutel vergeten? Zoek naar "TrendKnip" in de app "Sleutelhangertoegang" en verwijder wat je vindt.

**Op Windows**

- Open "Instellingen", "Apps", "Geïnstalleerde apps". Zoek TrendKnip en kies "Verwijderen". Vink "Verwijder de data van de applicatie" aan.
- Open Verkenner, typ `%APPDATA%` in de adresbalk en druk op Enter. Gooi daar de map `TrendKnip` weg.
- Typ `%LOCALAPPDATA%` in de adresbalk en druk op Enter. Zie je daar een map `app.trendknip.desktop`, gooi die dan weg.
- Leeg de Prullenbak.
- Een sleutel vergeten? Open "Referentiebeheer", "Windows-referenties", zoek naar "TrendKnip" en verwijder wat je vindt.

Clips en foutrapporten die je in een andere map hebt opgeslagen, verwijder je daar.

TrendKnip gebruikt geen toestemming van je Google-account. Je vindt de app dus niet op de [Google-pagina met gekoppelde apps](https://security.google.com/settings/security/permissions).

Wat je naar een AI-dienst, Postiz of een kanaal hebt gestuurd, verwijder je daar zelf. Daar gelden hun eigen regels.

## Foutrapport

Met **Foutrapport maken** slaat de app een tekstbestand op. Daarin staan versies, je systeem, instellingen en meldingen. Sleutels, transcripten, titels en mapnamen blijven weg. Lees het bestand voordat je het deelt. De app verstuurt het niet.

## Wijzigingen

Verandert de app wat hij opslaat of verstuurt, dan wijzigt deze tekst mee. De datum staat bovenaan.

<!-- EIGENAAR: vul hier het contactadres voor vragen over privacy in, vóór een openbare release. Zie DECISIONS.md. -->
