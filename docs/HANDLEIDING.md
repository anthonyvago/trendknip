# Handleiding TrendKnip

[English version](HANDLEIDING.en.md)

TrendKnip knipt korte, staande clips met ondertitels uit lange video's. Deze handleiding helpt je van installeren tot plaatsen. Woorden in vette letters staan precies zo in de app. Een pijltje betekent: klik eerst op het ene, dan op het andere.

- [Wat je nodig hebt](#wat-je-nodig-hebt)
- [Installeren op een Mac](#installeren-op-een-mac) of [op Windows](#installeren-op-windows)
- [De app voor het eerst starten](#de-app-voor-het-eerst-starten)
- [Een YouTube-sleutel maken](#een-youtube-sleutel-maken)
- [Een video vinden](#een-video-vinden)
- [Een clip maken van je eigen video](#een-clip-maken-van-je-eigen-video)
- [Een clip maken van een video uit Ontdekken](#een-clip-maken-van-een-video-uit-ontdekken)
- [Toestemming van mensen in de video](#toestemming-van-mensen-in-de-video)
- [Clips kiezen en aanpassen](#clips-kiezen-en-aanpassen)
- [Een clip opslaan als bestand](#een-clip-opslaan-als-bestand)
- [Een clip plaatsen via Postiz](#een-clip-plaatsen-via-postiz)
- [Betere highlights krijgen met AI](#betere-highlights-krijgen-met-ai)
- [De app er anders uit laten zien](#de-app-er-anders-uit-laten-zien)
- [Eigen ondertitelstijlen maken](#eigen-ondertitelstijlen-maken)
- [TrendKnip bijwerken](#trendknip-bijwerken)
- [Ruimte vrijmaken](#ruimte-vrijmaken)
- [Als iets niet lukt](#als-iets-niet-lukt)
- [TrendKnip verwijderen](#trendknip-verwijderen)

## Wat je nodig hebt

| | Mac | Windows |
|---|---|---|
| Computer | Een Mac met een Apple-chip (M1 of nieuwer) | Een pc met een Intel- of AMD-processor, 64-bits |
| Systeem | macOS 15 of nieuwer | Windows 11, of Windows 10 versie 22H2 |
| Werkt niet op | Een Mac met een Intel-processor | Windows op ARM |

Twijfel je over je Mac? Klik linksboven op het appelteken en op "Over deze Mac". Bij de chip moet "Apple" staan.

Houd ook ruimte vrij. Het aanbevolen spraakmodel is ongeveer 0,5 GB. Van elke video die je gebruikt, bewaart de app een kopie.

## Installeren op een Mac

TrendKnip heeft geen handtekening van Apple. Je Mac houdt de app daarom de eerste keer tegen. Dat is te verwachten. Ga alleen verder als je het bestand hebt gekregen van iemand die je vertrouwt.

1. Open het bestand `TrendKnip_<versie>_aarch64.dmg`.
2. Sleep TrendKnip naar de map Programma's (Applications).
3. Open de map Programma's en dubbelklik op TrendKnip. Je Mac meldt dat hij de app niet opent. Sluit die melding. Verplaats de app niet naar de prullenmand.
4. Open "Systeeminstellingen" en klik op "Privacy en beveiliging".
5. Scrol naar beneden en klik bij TrendKnip op "Open toch". Deze knop blijft [ongeveer een uur](https://support.apple.com/nl-nl/guide/mac-help/mh40616/mac) staan. Is hij weg, probeer dan eerst opnieuw om de app te openen.
6. Bevestig dat je de app wilt openen en vul je wachtwoord in als je Mac daarom vraagt.

Daarna open je TrendKnip gewoon met een dubbelklik. Beheert je werk of school de Mac, dan [kan deze keuze ontbreken](https://support.apple.com/nl-nl/102445). Vraag het dan aan de beheerder.

## Installeren op Windows

TrendKnip heeft geen handtekening die Windows herkent. Windows waarschuwt daarom. Dat is te verwachten. Ga alleen verder als je het bestand hebt gekregen van iemand die je vertrouwt.

1. Dubbelklik op `TrendKnip_<versie>_x64-setup.exe`.
2. Zie je een venster van SmartScreen? Klik op "Meer informatie" en daarna op "Toch uitvoeren".
3. Volg de stappen op het scherm. Je hebt geen beheerder nodig.
4. Open TrendKnip via het menu Start.

### Zie je geen knop "Toch uitvoeren"?

Dan houdt mogelijk Smart App Control de app tegen. Dat onderdeel van Windows 11 [kan geen uitzondering maken voor één app](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003). Je vindt het in "Windows-beveiliging", ["App & browserbeheer", "Smart App Control-instellingen"](https://support.microsoft.com/nl-nl/windows/security/windows-security/app-browser-control-in-the-windows-security-app).

Uitzetten kan, maar dan is je hele pc minder goed beschermd. Weer aanzetten lukt niet op elke pc. Op een pc van je werk vraag je dit aan de beheerder.

## De app voor het eerst starten

De eerste start duurt langer dan normaal. Daarna helpt de app je in zes stappen.

| Stap | Wat je doet |
|---|---|
| **Taal** | Kies Nederlands of English en klik op **Volgende**. |
| **Privacy en voorwaarden** | Lees de tekst, zet het vinkje en klik op **Akkoord en verder**. Deze stap kun je niet overslaan. |
| **YouTube-sleutel** | Alleen nodig voor Ontdekken. Maak de sleutel [zoals hieronder](#een-youtube-sleutel-maken) of klik op **Nu overslaan**. |
| **Highlights kiezen** | Laat **Zonder AI** staan om meteen te beginnen. |
| **Spraakmodel** | Klik op **Downloaden**. Je kunt intussen verder. Sla je dit over, dan downloadt de app het model bij je eerste video. |
| **Klaar** | Bekijk wat is ingesteld en klik op **Naar de app**. |

Alles is later te wijzigen bij **Instellingen**.

## Een YouTube-sleutel maken

Met een YouTube-sleutel laat de app zien wat er populair is op YouTube. Je maakt hem gratis bij Google, de eigenaar van YouTube. Werk je alleen met eigen video's, dan heb je dit niet nodig. Reken op ongeveer tien minuten. De pagina's van Google zijn in het Engels.

1. Ga naar **Instellingen** → **Trends** en klik op **Hoe kom ik aan een sleutel?**
2. Klik op **Google Cloud openen** en log in met je Google-account. Geef het project een naam, bijvoorbeeld TrendKnip, en klik op "Create". Een betaalrekening is niet nodig.
3. Klik in TrendKnip op **YouTube Data API openen**. Controleer of bovenaan je nieuwe project staat en klik op "Enable".
4. Klik in TrendKnip op **Pagina met sleutels openen**. Klik op "Create credentials" en daarna op "API key".
5. Kies bij "API restrictions" alleen "YouTube Data API v3" en klik op "Create".
6. Kopieer de sleutel en plak hem in TrendKnip bij **YouTube-sleutel**. Klik op **Bewaren**.
7. De app test de sleutel meteen. Zie je **De sleutel werkt.**, dan ben je klaar. Met **Sleutel testen** kan dat later opnieuw.

Deel je sleutel met niemand, ook niet als je hulp vraagt. Heb je hem toch gedeeld, verwijder hem dan bij Google en maak een nieuwe.

## Een video vinden

![Het scherm Ontdekken met kaarten van video's, onderwerpen en filters](beelden/ontdekken.png)

Open **Ontdekken**. De lijst **Populair** staat al klaar. YouTube vult die vooral met muziek, films en games. Voor andere video's voeg je zelf onderwerpen of kanalen toe.

### Een onderwerp volgen

1. Klik op **+ Onderwerp**.
2. Vul bij **Zoekterm** een onderwerp in, zoals moestuin.
3. Klik op **Onderwerp toevoegen**.

Je ziet de meest bekeken video's van de laatste zeven dagen over dat onderwerp.

### Een kanaal volgen

Klik onder een video op de drie puntjes en dan op **Kanaal volgen**. Of klik op **+ Onderwerp**, kies **Kanalen** en plak de link van het kanaal. Dit is ook handig voor je eigen kanaal.

### De lijst kleiner maken

- Kies boven de video's een land, categorie, periode, lengte, taal of licentie. Met **Filters wissen** zie je alles weer.
- Met **Alleen Creative Commons** zie je video's die je mag hergebruiken als je de maker noemt.
- Klik op het boekenleggertje om een video te bewaren. Je vindt hem terug bij **Bewaard**.
- Achter de drie puntjes staan ook **Verbergen** en **Kanaal verbergen**. Verborgen video's haal je terug bij **Verborgen**.

Livestreams en video's korter dan 3 minuten zie je standaard niet. Dat wijzig je bij **Instellingen** → **Trends**.

### De lijst bijwerken

De lijst werkt zichzelf elke 3 uur bij zolang de app open is. Wil je niet wachten, klik dan op **Nu bijwerken**. Zijn er nieuwe video's, dan verschijnt bovenaan een knop. Klik erop om ze te zien.

YouTube staat 100 zoekacties per dag toe. Bij elke 3 uur bijwerken passen er 10 onderwerpen. Wil je er meer, dan stelt de app voor om minder vaak bij te werken. Je kiest dit ook zelf bij **Instellingen** → **Trends** → **Lijst bijwerken**.

### Bijwerken als het venster dicht is

Zet **Actief blijven in de achtergrond** aan bij **Instellingen** → **Trends**. Sluit je daarna het venster, dan blijft TrendKnip draaien. Je ziet een pictogram bovenaan in de menubalk (Mac) of rechtsonder in het systeemvak (Windows). Klik erop, in Windows met de rechtermuisknop, en kies **TrendKnip openen** of **TrendKnip afsluiten**.

## Een clip maken van je eigen video

![Het venster waarin je aangeeft waarom je een video mag gebruiken](beelden/rechten.png)

1. Open **Projecten** en klik op **Video toevoegen**. Je kunt een bestand ook naar het venster slepen.
2. Kies bij **Waarom mag je deze video gebruiken?** voor **Het is mijn eigen video**.
3. Heb je al een ondertitelbestand? Voeg het toe bij **Ondertitelbestand (.srt)**. De app hoeft de spraak dan niet uit te schrijven. De ondertitels lopen wel iets minder precies mee.
4. Klik op **Highlights zoeken**.

De app werkt nu alle stappen af, van **Voorbereiden** tot **Klaar**. Je kunt intussen iets anders doen. De clips verschijnen vanzelf.

- Dit werkt met mp4, mov, mkv, webm, m4v, mp3, wav en m4a.
- Hoelang het duurt, hangt af van je computer en de lengte van de video. Zonder videokaart van NVIDIA kan een lange video veel tijd kosten.
- De app verwerkt één video tegelijk. De rest wacht in de rij.
- Met **Annuleren** stop je. Met **Verdergaan** ga je later door waar het stopte. Sluit je de app tijdens het zoeken, dan gaat hij na het openen vanzelf verder.

## Een clip maken van een video uit Ontdekken

1. Klik op de video. Je ziet de speler van YouTube, de cijfers en de licentie.
2. Kies bij **Waarom mag je deze video gebruiken?** wat voor jou klopt.
3. Klik op **Highlights zoeken**.
4. Vraagt de app om een bestand? Klik op **Bestand kiezen** en kies de video op je computer.

### Welke keuze past bij jou?

| Keuze | Wanneer | Wat de app vraagt |
|---|---|---|
| **Het is mijn eigen video** | Je hebt hem zelf gemaakt | Niets extra |
| **Ik heb toestemming** | De maker vindt het goed | Waar dat uit blijkt, bijvoorbeeld een mail met datum |
| **De video is Creative Commons** | YouTube meldt die licentie | Niets. De app vult de bronvermelding in. |
| **Geen recht, of ik weet het niet** | In alle andere gevallen | De app maakt geen clips. Vraag de maker eerst om toestemming. |

Je bent zelf verantwoordelijk voor deze keuze. De app bewaart hem met de datum. Heb je toestemming, vul dan in je project ook de **Bronvermelding** in, als je dat met de maker hebt afgesproken.

### Video's laten ophalen door de app

De app kan een video ook zelf ophalen van YouTube, met het programma yt-dlp. Dit staat standaard uit. YouTube heeft het niet goedgekeurd. Volgens de voorwaarden van YouTube mag je alleen downloaden als YouTube dat toestaat. YouTube kan je sleutel blokkeren, en dan werkt Ontdekken niet meer.

Wil je het toch gebruiken?

1. Ga naar **Instellingen** → **Importeren**.
2. Zet **Video's ophalen met yt-dlp** aan.
3. Lees de uitleg en klik op **Ik begrijp het, zet aan**.

Daarna haalt **Highlights zoeken** de video eerst op. Duurt de video langer dan 3 uur of is hij groter dan 5 GB, dan vraagt de app eerst of je dat wilt.

YouTube weigert een download regelmatig. De app probeert het één keer en omzeilt niets. Klik dan op **Bestand kiezen**. Je keuze en de gegevens van de video blijven bewaard.

## Toestemming van mensen in de video

Zijn er mensen herkenbaar in beeld of te horen? Dan kan ook hun toestemming nodig zijn, naast die van de maker. Vraag die vooraf: voordat je opneemt, verwerkt of plaatst.

De regels verschillen per land. Let extra op in de EU en in de Amerikaanse staat Illinois. Daar gelden strenge regels voor gegevens over gezichten en stemmen en voor het opnemen van gesprekken. Meer hierover staat in het [privacybeleid](PRIVACY.md#gezichten-stemmen-en-toestemming).

TrendKnip zoekt op je eigen computer waar gezichten zijn, om mensen in beeld te houden. De app herkent niet wie iemand is.

## Clips kiezen en aanpassen

![Het scherm om clips te bewerken, met links de clips, in het midden de video en rechts het transcript](beelden/bewerken.png)

Open je project. Links staan de clips, de beste eerst. Het getal is een score van 0 tot 100. Heb je **Zonder AI** gekozen, dan gaat de score over tempo, vragen, getallen en stiltes. De app begrijpt de inhoud dan niet. Kijk en luister dus altijd zelf.

### Goedkeuren of afwijzen

Klik op **Goedkeuren** als je een clip wilt gebruiken, of op **Afwijzen** als dat niet zo is. Exporteren kan pas na het goedkeuren.

### Begin en einde aanpassen

Sleep de grepen aan de uiteinden van de clip, onder de video. Of klik in het **Transcript** op een woord en kies **Begin hier** of **Eindig hier**.

### Een fout in de ondertitels verbeteren

1. Dubbelklik in het **Transcript** op het woord.
2. Typ het goede woord en druk op Enter.

Maak je het vak leeg, dan verdwijnt het woord uit de ondertitels. Het geluid verandert niet.

### De ondertitels anders laten zien

Kies bij **Ondertitels** een stijl en schuif de **Hoogte** omhoog of omlaag. Met **Standaard** zet je de hoogte terug.

### Iemand beter in beeld zetten

Kies onder **Kader** een van deze knoppen:

- **Automatisch**: het kader volgt wie er spreekt. Praten er twee mensen tegelijk en passen ze niet samen in het kader, dan zie je het hele beeld.
- **Midden**: het kader staat vast in het midden.
- **Zelf kiezen**: sleep het beeld naar de goede plek.
- **Hele beeld**: alles past in de clip, met een wazige achtergrond.

De app vergist zich soms in wie er spreekt. Kies dan **Zelf kiezen**. Daarboven kies je tussen staand (9:16), vierkant (1:1) en liggend (16:9).

### Een vergissing herstellen

Klik bovenaan op de gebogen pijlen om iets ongedaan te maken of opnieuw te doen. De app slaat alles vanzelf op.

### Sneller werken met het toetsenbord

| Toets | Wat er gebeurt |
|---|---|
| Spatie | **Afspelen of pauzeren** |
| ← en → | Een seconde terug of vooruit |
| ↑ en ↓ | Vorige of volgende clip |
| I | **Clip hier laten beginnen** |
| O | **Clip hier laten eindigen** |
| A | **Goedkeuren** |
| X | **Afwijzen** |
| Ctrl Z, op een Mac ⌘ Z | **Ongedaan maken** |
| Shift Ctrl Z, op een Mac Shift ⌘ Z | **Opnieuw uitvoeren** |
| ? | Alle sneltoetsen tonen |

## Een clip opslaan als bestand

1. Keur de clip goed.
2. Klik op **Clip exporteren**.
3. Is de clip klaar, klik dan op **Toon in Finder** (Mac) of **Toon in Verkenner** (Windows).

Bij **Exportopties** kies je een andere map. Zet daar **Ook een ondertitelbestand maken** aan als je de ondertitels ook los nodig hebt. Meer keuzes, zoals de bestandsnaam en het geluidsniveau, staan bij **Instellingen** → **Exporteren**.

Pas je de clip later aan, klik dan op **Opnieuw exporteren**. Het oude bestand blijft staan.

## Een clip plaatsen via Postiz

Postiz is een aparte dienst die berichten op je kanalen plaatst, zoals YouTube, TikTok en Instagram. Je hebt daar een eigen account voor nodig. Bekijk vooraf de prijs op de website van Postiz. Zonder Postiz kun je je clips gewoon opslaan en zelf plaatsen.

### Postiz koppelen, één keer

1. Voeg je kanalen toe in Postiz.
2. Ga in TrendKnip naar **Instellingen** → **Postiz**.
3. Kies **Postiz Cloud**. Kies alleen **Eigen server** als jij of iemand anders Postiz zelf heeft geïnstalleerd.
4. Kopieer in Postiz de sleutel. Je vindt hem onder "Settings", "Developers", "Public API".
5. Plak hem bij **Sleutel van Postiz** en klik op **Bewaren**.
6. Klik op **Verbinding testen**.

### Een bericht klaarzetten

1. Open **Publiceren** en kies een of meer goedgekeurde clips.
2. Kies onder **Kanalen** waar ze naartoe gaan.
3. Controleer onder **Teksten** de titel, tekst en hashtags. De app vult een voorstel in. Met **Aanpassen** geef je een kanaal een eigen tekst.
4. Gebruik je materiaal van een ander? Beantwoord dan **Wat voeg je zelf toe?** en controleer de bronvermelding.
5. Bekijk **Instellingen per kanaal**. Bij YouTube staat **Alleen jij (privé)** al klaar.
6. Kies **Concept**, **Inplannen** of **Nu plaatsen**, zoals in de tabel hieronder.
7. Klik op de knop eronder, bijvoorbeeld **Concept klaarzetten**. Laat de app open tot alles is verstuurd.

| Keuze | Wat er gebeurt |
|---|---|
| **Concept** | Het bericht staat klaar in Postiz. Er gaat niets online. |
| **Inplannen** | Postiz plaatst het bericht op het moment dat je kiest. TrendKnip hoeft dan niet open te staan. |
| **Nu plaatsen** | Het bericht gaat direct online, nadat je het nog een keer hebt bevestigd. |

Begin met een concept. Dan kun je in Postiz rustig kijken of alles klopt.

### Zien wat er gepland staat

Klik bij **Publiceren** op **Kalender**. Met **Status verversen** vraagt de app aan Postiz wat er al online staat.

### Als één kanaal mislukt

De andere berichten staan er dan gewoon. Klik bij het mislukte bericht op **Opnieuw proberen**. De app kijkt eerst of het bericht al in Postiz staat. Staat er **Onduidelijk**, kijk dan zelf in Postiz en op je kanaal. Kies daarna wat klopt.

### TikTok met een eigen server

Heeft TikTok de app van je eigen Postiz-server nog niet goedgekeurd? Dan zijn je berichten alleen privé zichtbaar. Er kunnen dan hooguit 5 gebruikers per 24 uur plaatsen, met accounts die op privé staan.

### Waarom vraagt de app wat ik zelf toevoeg?

YouTube en Facebook geven kanalen die vooral video's van anderen herplaatsen minder bereik. Uitleg, kritiek of een eigen reactie helpt, maar geeft geen garantie.

## Betere highlights krijgen met AI

Zonder AI let de app op tempo, vragen, getallen en stiltes. Een AI kijkt naar wat er wordt gezegd. Ga naar **Instellingen** → **Highlights kiezen**. Bovenaan staat steeds wat de volgende analyse gebruikt.

| Keuze | Kosten | Wat er naar buiten gaat |
|---|---|---|
| **Zonder AI** | Gratis | Niets |
| **AI op je eigen computer (Ollama)** | Gratis | Niets, zolang Ollama op je eigen computer draait |
| **Claude van Anthropic** | Volgens de prijzen van Anthropic | De tekst van wat er wordt gezegd |
| **OpenAI of een vergelijkbare dienst** | Volgens de prijzen van de dienst | De tekst van wat er wordt gezegd |
| **Gemini van Google** | Volgens de prijzen van Google | De tekst van wat er wordt gezegd |

### Een AI-dienst gebruiken

1. Kies de dienst, lees de melding en klik op **Begrepen, deze AI gebruiken**.
2. Klik op **Sleutel aanmaken op de website** en maak daar een sleutel.
3. Plak de sleutel in TrendKnip en klik op **Bewaren**.
4. Kies een **Model**.

### Ollama gebruiken

1. Kies **AI op je eigen computer (Ollama)** en klik op **Ollama downloaden**.
2. Installeer en start Ollama. Klik in TrendKnip op **Opnieuw controleren**.
3. Klik op **Nog een model downloaden** en vul de naam van een model in. Neem er een dat kleiner is dan het geheugen van je computer.

Ollama biedt ook modellen aan die op hun eigen servers draaien. TrendKnip gebruikt die niet, omdat je tekst dan je computer verlaat.

### Zeggen waar de AI op moet letten

Ga naar **Instellingen** → **Clips** en vul iets in bij **Waar moet de AI op letten?** Bijvoorbeeld: zoek vooral grappige momenten. Je kiest hier ook hoe lang clips mogen zijn en hoeveel je er per video krijgt.

## De app er anders uit laten zien

![Het scherm om een thema aan te passen, met een voorbeeld](beelden/thema.png)

Ga naar **Instellingen** → **Uiterlijk**. Daar kies je de taal en een thema: **Montage**, **Daglicht** of **Hoog contrast**. Met **Meegaan met je computer** wisselt de app mee tussen licht en donker.

### Je eigen thema maken

1. Klik bij een thema op **Kopie aanpassen**.
2. Kies je kleuren, **Ronde hoeken** en **Tekstgrootte**. De hele app laat je wijzigingen meteen zien.
3. Meldt de app te weinig contrast? Klik op de voorgestelde kleur.
4. Klik op **Thema opslaan**.

### Een thema delen

Klik bij je eigen thema op **Exporteren** en stuur het bestand naar iemand anders. Die klikt op **Thema importeren**. Met **Standaardthema's terugzetten** kies je weer de thema's van de app. Je eigen thema's blijven bestaan.

## Eigen ondertitelstijlen maken

Er zijn vier stijlen: **Groot en fel**, **Karaoke**, **Rustig onderaan** en **In een vak**.

1. Ga naar **Instellingen** → **Ondertitels**.
2. Klik bij een stijl op **Kopie aanpassen**.
3. Kies het lettertype, de grootte, de kleuren en hoe het gesproken woord opvalt. Je ziet meteen een voorbeeld.
4. Klik op **Stijl opslaan**.

De stijl die je hier kiest, geldt voor nieuwe clips. Per clip kun je altijd een andere kiezen. Stijlen deel je net als thema's, met **Exporteren** en **Stijl importeren**.

## TrendKnip bijwerken

De app kijkt bij het starten en daarna één keer per dag of er een nieuwe versie is. Is die er, dan staat er **Update** bij Instellingen.

1. Ga naar **Instellingen** → **Updates**.
2. Klik op **Update downloaden**.
3. Klik op **Installeren en herstarten**.

Loopt er nog een taak, installeer de update dan zodra die klaar is. Je projecten blijven bewaard.

Zie je **In deze versie zijn updates niet ingesteld.**, dan krijg je een nieuwe versie als bestand. Installeer die over de oude heen. Sluit TrendKnip op een Mac eerst af en kies bij het slepen voor vervangen.

Haalt de app video's op van YouTube, dan heeft het downloadprogramma eigen updates op hetzelfde scherm. Werkt een nieuwe versie daarvan niet goed, klik dan op **Vorige versie**.

## Ruimte vrijmaken

Bij **Instellingen** → **Opslag** zie je hoeveel ruimte de app gebruikt.

- Een video verwijder je bij **Projecten** met **Verwijderen**. Je eigen bestand en clips die je hebt geëxporteerd, blijven staan.
- De app ruimt de kopie van een video vanzelf op als je er een clip van hebt geëxporteerd en hem daarna 14 dagen niet gebruikt. Je clips en teksten blijven bewaard. Wijzig dit bij **Instellingen** → **Importeren**.
- Een spraakmodel dat je niet gebruikt, verwijder je bij **Instellingen** → **Transcriptie**.

Zie je **Het videobestand is opgeruimd**? Klik op **Bestand kiezen** en kies dezelfde video opnieuw. Dan kun je weer kijken en exporteren.

Verwijder zelf geen bestanden uit de map van TrendKnip. De app raakt ze dan kwijt.

## Als iets niet lukt

| Wat er gebeurt | Wat je kunt doen |
|---|---|
| De Mac opent de app niet | Volg stap 3 tot en met 6 van [Installeren op een Mac](#installeren-op-een-mac). |
| Windows blokkeert de app | Zie [Installeren op Windows](#installeren-op-windows). |
| **Het onderdeel dat video verwerkt, is niet gestart.** | Klik op **Opnieuw proberen**. Een virusscanner kan de eerste start vertragen. Blijft het misgaan, installeer TrendKnip dan opnieuw. |
| Ontdekken blijft leeg | Klik op **Sleutel testen** bij **Instellingen** → **Trends** en volg de melding. Kijk ook of er filters aanstaan. |
| De zoekacties van vandaag zijn op | Wacht tot de tijd die de app noemt. Verwijder of pauzeer onderwerpen als dit vaker gebeurt. |
| YouTube geeft een video niet vrij | Klik op **Bestand kiezen**. Kijk bij **Instellingen** → **Updates** ook of er een nieuwe versie van het downloadprogramma is. |
| De app vindt geen clips | Kies een kortere lengte bij **Instellingen** → **Clips**, of een andere manier bij **Highlights kiezen**. In een video zonder spraak vindt de app niets. |
| Het zoeken duurt lang | Kies een kleiner model bij **Instellingen** → **Transcriptie**. Dat maakt wel meer fouten. |
| Er staan veel fouten in de tekst | Kies een groter model of zet de **Gesproken taal** vast. Losse woorden verbeter je in het transcript. |
| De verkeerde persoon is in beeld | Kies onder **Kader** voor **Zelf kiezen** of **Hele beeld**. |
| Je sleutel is niet opgeslagen | Ontgrendel de sleutelhanger van je computer en probeer het opnieuw. |
| Je computer heeft te weinig ruimte | Zie [Ruimte vrijmaken](#ruimte-vrijmaken). |
| Postiz is niet bereikbaar | Controleer je internet. Gebruik je een eigen server, controleer dan het adres. |
| Je kunt een kanaal niet kiezen | Verbind het opnieuw in Postiz en ververs daarna de lijst met kanalen. |

### Hulp vragen

Ga naar **Instellingen** → **Over** en klik op **Foutrapport maken**. Lees het bestand eerst zelf. Er staan geen sleutels, transcripten of titels in. Jij bepaalt wie het krijgt. De app verstuurt niets.

## TrendKnip verwijderen

De app en je gegevens staan apart. Verwijder je alleen de app, dan blijven je projecten bewaard voor later.

### Eerst, als je ook je gegevens wilt wissen

1. Zet clips die je wilt houden in een andere map. Heb je geen eigen map gekozen, dan staan ze in de map van TrendKnip.
2. Verwijder je sleutels bij **Instellingen**, onder **Trends**, **Highlights kiezen** en **Postiz**.
3. Trek de sleutels ook in op de websites waar je ze hebt gemaakt.
4. Klik bij **Instellingen** → **Opslag** op **Map tonen**. Zo weet je welke map je straks weggooit.
5. Sluit TrendKnip af. Staat het pictogram nog in de menubalk of het systeemvak, kies daar dan **TrendKnip afsluiten**.

### Op een Mac

1. Sleep TrendKnip uit de map Programma's naar de prullenmand.
2. Wil je ook je gegevens wissen? Open Finder, kies "Ga", "Ga naar map" en vul in: `~/Library/Application Support`. Gooi daar de map `TrendKnip` weg.
3. Kijk ook in `~/Library/WebKit` en `~/Library/Caches`. Zie je daar een map `app.trendknip.desktop`, gooi die dan weg. Daarin staan kleine gegevens van het venster.

### Op Windows

1. Open "Instellingen", "Apps", "Geïnstalleerde apps". Zoek TrendKnip en kies "Verwijderen".
2. Vink "Verwijder de data van de applicatie" aan als je ook de gegevens van het venster wilt wissen. Je projecten en clips blijven dan nog staan.
3. Wil je die ook wissen? Open Verkenner, typ `%APPDATA%` in de adresbalk en druk op Enter. Gooi daar de map `TrendKnip` weg.

### Je sleutels vergeten?

Zoek naar "TrendKnip" in de app "Sleutelhangertoegang" (Mac) of bij "Windows-referenties" in "Referentiebeheer" (Windows).

Wat je via Postiz hebt geplaatst of klaargezet, verwijder je in Postiz of op het kanaal zelf.

## Meer weten

- [Privacybeleid](PRIVACY.md): wat er op je computer blijft en wat naar welke dienst gaat. In de app staat het bij **Instellingen** → **Over**.
- [Voorwaarden van YouTube](https://www.youtube.com/t/terms)
