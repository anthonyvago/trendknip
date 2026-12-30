# Testplan

Met deze lijst test je TrendKnip op een echte Mac en een echte Windows-pc. De bouw gebeurde op Linux. Wat hier niet is afgevinkt, is op macOS en Windows niet bewezen.

## Zo werk je

- Loop de lijst op beide computers van boven naar beneden door. Vul in de kolommen Mac en Win een ✓ in als het klopt en een ✗ als het misgaat.
- Schrijf bij een ✗ op wat je zag en voeg een foutrapport toe (**Instellingen** → **Over** → **Foutrapport maken**).
- De kolom Automatisch noemt de test die dit onderdeel al dekt. "Nee" betekent dat alleen jij dit kunt controleren.

De meeste automatische tests draaien op Linux, met nagebootste antwoorden van YouTube, Postiz en AI-diensten. Er is niets getest met een echt YouTube-, Postiz- of AI-account.

## Voorbereiding

| | Mac | Windows |
|---|---|---|
| Datum | | |
| Versie van TrendKnip | | |
| Model en processor | | |
| Versie van het systeem | | |
| NVIDIA-videokaart | n.v.t. | |

Dit heb je nodig:

- Een Mac met Apple-chip en macOS 15 of nieuwer. Een pc met Windows 11. Test Windows 10 22H2 apart als je dat wilt ondersteunen.
- Een gebruiker op de computer waar TrendKnip nog nooit heeft gestaan
- De installer van deze versie. Voor de updatetest ook een nieuwere versie. Zie [BOUWEN.md](BOUWEN.md).
- Een eigen video van 5 tot 15 minuten, met één of twee sprekers en minstens één camerawissel. Laat iemand aan het begin zichtbaar in de handen klappen.
- Een YouTube-sleutel, een Postiz-account met een testkanaal, en eventueel een sleutel van een AI-dienst

Gebruik alleen video's waarop je rechten hebt. Staan er anderen herkenbaar in, vraag dan vooraf toestemming. In de EU en Illinois zijn de regels voor opnames en biometrische gegevens streng.

## Fase 0: basis

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 0.1 | Open op GitHub de laatste run van CI voor deze versie. | Alle controles zijn groen: lint, typecontrole, tests, kwetsbaarheden en gelekte sleutels. | `ci.yml` | n.v.t. | n.v.t. |
| 0.2 | Open **Instellingen** → **Over** → **Licenties bekijken**. | Je ziet de herkomst van de overgenomen code, met licentie. | Nee | | |

## Fase 1: installeren, starten, bijwerken en verwijderen

Dit is ook de rij "Installatie" uit [hoofdstuk 13.5](../SPECIFICATION.md#135-tests). `smoke_installed.py` draait in de workflow "Desktop installers" op echte macOS- en Windows-runners. Kijk of die run voor deze versie groen is. Zo niet, dan telt "Automatisch" hier niet.

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 1.1 | Download de installer met een browser. Volg de [handleiding](HANDLEIDING.md#wat-je-nodig-hebt) letterlijk. | De waarschuwingen en knoppen zijn precies zoals beschreven. Installeren lukt zonder beheerder op Windows. | Alleen het installeren, niet de waarschuwingen | | |
| 1.2 | Alleen Windows 11: kijk of Smart App Control aanstaat en herhaal 1.1 op zo'n pc. | Noteer wat er gebeurt. De verwachting is dat Windows de app blokkeert `[inference]`. | Nee | n.v.t. | |
| 1.3 | Start de app. | Het venster toont eerst **De app wordt gestart…** en daarna de eerste stap. | `smoke_installed.py`, zonder naar het scherm te kijken | | |
| 1.4 | Doorloop de eerste start. Probeer verder te gaan zonder vinkje bij de voorwaarden. | Zonder akkoord kom je niet verder. De andere stappen kun je overslaan. | `onboarding.spec.ts` | | |
| 1.5 | Start de app een tweede keer terwijl hij al open is. | Het bestaande venster komt naar voren. Er komt geen tweede. | Nee | | |
| 1.6 | Sluit de app. Zoek in Activiteitenweergave (Mac) of Taakbeheer (Windows) naar TrendKnip, python, ffmpeg en deno. | Na uiterlijk 10 seconden draait er niets meer van TrendKnip. | `smoke_installed.py`, `process_tree.rs` | | |
| 1.7 | Start een analyse en beëindig TrendKnip geforceerd. Kijk daarna weer zoals bij 1.6. | Er blijft geen proces van TrendKnip achter. | `smoke_installed.py`, zonder lopende analyse | | |
| 1.8 | Maak een voorbeeldclip in de geïnstalleerde app. Zie 2.1 tot en met 2.6. | De clip speelt af. | Nee | | |
| 1.9 | Installeer een nieuwere versie via **Instellingen** → **Updates**. | De app downloadt, start opnieuw en toont het nieuwe versienummer. Projecten, instellingen en sleutels zijn er nog. | Alleen vinden, downloaden en weigeren, op Linux | | |
| 1.10 | Zoek na 1.9 naar oude bestanden. Zet daarvoor vóór de update een leeg bestand `oud.py` in de map van de app. Windows: `%LOCALAPPDATA%\TrendKnip\resources\backend\trendknip`. Mac: `/Applications/TrendKnip.app/Contents/Resources/resources/backend/trendknip`. | Dat bestand is weg na de update. De app start normaal. | `smoke_installed.py`, bij opnieuw installeren | | |
| 1.11 | Installeer dezelfde versie nog eens over de bestaande heen. | Dat lukt. Projecten blijven staan. | `smoke_installed.py` | | |
| 1.12 | Start een analyse en probeer intussen een update te installeren. | De app weigert, met de melding **Er loopt nog een taak. Installeer de update zodra die klaar is.** | `UpdatesProvider.test.tsx` | | |
| 1.13 | Verwijder de app volgens de [handleiding](HANDLEIDING.md#trendknip-verwijderen), zonder je gegevens te wissen. Installeer daarna opnieuw. | Je projecten zijn er nog. | `smoke_installed.py` | | |
| 1.14 | Verwijder app én gegevens volgens de handleiding. Zoek op "TrendKnip" in Finder of Verkenner en in de sleutelhanger. | Er is niets meer over. Noteer mappen die de handleiding niet noemt. | Nee | | |

Doe 1.13 en 1.14 als laatste.

## Fase 2: clips uit eigen bestanden

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 2.1 | Voeg je testvideo toe met **Video toevoegen**. Sleep daarna een tweede video naar het venster. | Beide video's staan bij **Projecten**. | `projects.spec.ts` | | |
| 2.2 | Kies **Het is mijn eigen video** en klik op **Highlights zoeken**, met **Zonder AI**. | Elke stap toont voortgang. Daarna verschijnen de clips, met "Zonder AI" erbij. | `analysis.spec.ts`, `test_quick.py`, `test_pipeline_e2e.py` | | |
| 2.3 | Speel drie clips af in de app. | Het kader is 9:16. Ondertitels lopen mee en zijn leesbaar. Het kader springt bij een camerawissel en schuift er niet doorheen. | `test_framing.py`, `test_reframe.py`, `captions.spec.ts` | | |
| 2.4 | Verander het begin en einde, verbeter een woord en kies een andere stijl. Klik op **Ongedaan maken**. Sluit het project en open het weer. | Alles werkt en is bewaard. | `editor.spec.ts` | | |
| 2.5 | Keur een clip goed en klik op **Clip exporteren**. Klik op **Toon in Finder** of **Toon in Verkenner**. | De map opent met het bestand geselecteerd. | `editor.spec.ts`, zonder de map te openen | | |
| 2.6 | Speel het bestand af in QuickTime of Media Player, en op je telefoon. | Het bestand speelt af in 1080 × 1920. Beeld, kader en ondertitels zijn gelijk aan het voorbeeld in de app. | `test_export_render.py`, `captions.spec.ts` | | |
| 2.7 | Exporteer ook in 1:1 en 16:9, met **Ook een ondertitelbestand maken** aan. | Beide formaten kloppen. Naast elke video staat een `.srt`. | `test_export_render.py`, `test_captions.py` | | |
| 2.8 | Start een analyse. Sluit de app tijdens het transcriberen en open hem weer. | De taak gaat verder. Wat klaar was, wordt niet opnieuw gedaan. | `test_resume.py`, `test_pipeline_e2e.py` | | |
| 2.9 | Annuleer een analyse en klik op **Verdergaan**. | De taak gaat verder bij de stap waar je stopte. | `test_jobs.py` | | |
| 2.10 | Gebruik een bestand met spaties, accenten en een emoji in de naam. Exporteer naar een map met een spatie in de naam. | Dat werkt. | `test_filenames.py` | | |
| 2.11 | Alleen met NVIDIA: vergelijk een analyse met en zonder **Videokaart gebruiken**. | Beide werken. Met videokaart gaat het sneller. | Nee, alleen de terugval: `test_transcribe.py` | n.v.t. | |
| 2.12 | Exporteer met **Sneller exporteren met de videokaart** aan en uit. | Beide bestanden spelen af. | `test_export_render.py`, zonder echte videokaart | | |

## Fase 3: ontdekken

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 3.1 | Maak een YouTube-sleutel met alleen de uitleg in de app. Klik op **Sleutel testen**. | De uitleg klopt met de schermen van Google. De app meldt **De sleutel werkt.** | Alleen met nagebootste antwoorden: `test_discover_api.py`, `settings.spec.ts` | | |
| 3.2 | Open **Ontdekken**. | De lijst vult zich. Elke kaart heeft miniatuur, titel, kanaal, duur, weergaven, datum, licentie en YouTube-vermelding. | `test_discover_sync.py`, `discover.spec.ts` | | |
| 3.3 | Open een video en speel hem af in de app. | De officiële speler werkt, zonder foutmelding. | De pagina wel, echt afspelen niet: `discover.spec.ts` | | |
| 3.4 | Voeg een onderwerp en een kanaal toe. | Beide lijsten krijgen video's die passen. | `discover.spec.ts`, `test_discover_api.py` | | |
| 3.5 | Voeg meer onderwerpen toe dan bij 3 uur passen (10). | De app weigert en stelt een langer interval voor. | `test_discover_planning.py`, `discover.spec.ts` | | |
| 3.6 | Laat de app langer dan 3 uur open. Noteer de tijd naast **Nu bijwerken** voor en na. | De lijst is vanzelf bijgewerkt. Hij verspringt niet terwijl je leest. | `test_discover_sync.py`, met een nagebootste klok | | |
| 3.7 | Laat de computer een nacht slapen en open hem weer. | De app werkt één keer bij, niet meerdere keren achter elkaar. | `test_discover_sync.py`, met een nagebootste klok | | |
| 3.8 | Klik na een dag gebruik op **+ Onderwerp** en kijk naar het aantal zoekacties. | Het blijft onder de 100. Er blijven er 20 vrij voor **Nu bijwerken**. | `test_discover_planning.py`, `test_discover_sync.py` | | |
| 3.9 | Zet het internet uit en open Ontdekken. | De laatste lijst blijft zichtbaar, met tijdstip en een duidelijke melding. | `discover.spec.ts` | | |
| 3.10 | Oude gegevens verdwijnen na 30 dagen. | Niet met de hand te testen zonder een maand te wachten. Controleer of de automatische test groen is. | `test_discover_sync.py`, `test_retention.py` | n.v.t. | n.v.t. |
| 3.11 | Zet bij **Instellingen** → **Trends** de schakelaar **Actief blijven in de achtergrond** aan en sluit het venster. Open de app via het pictogram en kies daarna **TrendKnip afsluiten**. | De app blijft draaien, komt terug en stopt helemaal. Controleer het stoppen zoals bij 1.6. | Alleen de schakelaar: `settings.spec.ts` | | |

## Fase 4: van trend naar clip

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 4.1 | Open een video uit Ontdekken en probeer te starten zonder keuze. Kies daarna **Geen recht, of ik weet het niet**. | De knop **Highlights zoeken** werkt in beide gevallen niet. De app legt uit waarom. | `rights.spec.ts` | | |
| 4.2 | Analyse zonder rechtenkeuze, buiten het scherm om. | Alleen automatisch. De backend weigert met `rights_required`. | `test_rights.py`, `test_youtube_import.py` | n.v.t. | n.v.t. |
| 4.3 | Kijk bij een video met standaardlicentie naar de keuze Creative Commons. | Die is niet te kiezen. | `test_rights.py`, `RightsForm.test.tsx` | | |
| 4.4 | Laat de importmodule uit. Kies bij je eigen YouTube-video het recht en klik op **Highlights zoeken**. | De app vraagt om een bestand. Daarna start de analyse, met titel en keuze behouden. | `rights.spec.ts` | | |
| 4.5 | Zet **Video's ophalen met yt-dlp** aan bij **Instellingen** → **Importeren**. | De app waarschuwt eerst. Na **Uit laten** blijft hij uit. | `settings.spec.ts` | | |
| 4.6 | Neem een andere eigen YouTube-video. Maak de rechtenkeuze en klik één keer op **Highlights zoeken**. | De video wordt opgehaald en er komen clips, of YouTube weigert (zie 4.7). | Met een nagebootste download: `test_youtube_import.py` | | |
| 4.7 | Weigert YouTube? Klik op **Bestand kiezen**. Weigert YouTube niet, zet dan tijdens het ophalen het internet uit. | De reden is duidelijk. Na het kiezen gaat dezelfde taak verder. Je keuze en de gegevens zijn er nog. | `test_youtube_import.py`, `ImportProblem.test.tsx` | | |
| 4.8 | Annuleer een lopende download. | De download stopt. Er blijft geen half bestand of proces achter. | `test_youtube_import.py` | | |

Doe 4.6 alleen als je het risico uit [besluit B1](BESLUITEN.md) aanvaardt. De module botst met de voorwaarden van YouTube, ook bij je eigen video's.

## Fase 5: publiceren

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 5.1 | Koppel Postiz en klik op **Verbinding testen**. | **De verbinding werkt.** Je testkanalen staan bij **Publiceren**. | Met nagebootste antwoorden: `test_publish_client.py` | | |
| 5.2 | Zet een clip klaar als **Concept**. Kijk in Postiz. | Het concept staat er één keer, met de goede video, tekst en het goede kanaal. Er is niets online. | Met nagebootste antwoorden: `test_publish_sending.py`, `publish.spec.ts` | | |
| 5.3 | Zet een clip klaar en verbreek tijdens het uploaden het internet. Herstel het en klik op **Opnieuw proberen**. | Het bericht staat precies één keer in Postiz. | `test_publish_sending.py` | | |
| 5.4 | Verstuur twee berichten. Schakel vooraf één kanaal uit in Postiz, na het laden van de lijst. | Het ene mislukt met uitleg, het andere lukt. | `test_publish_sending.py`, `publish.spec.ts` | | |
| 5.5 | Plan een bericht op het testkanaal over 15 minuten. Sluit TrendKnip. | Het bericht komt op tijd online. De kalender toont de juiste lokale tijd en na verversen **Geplaatst**. | De tijdzone: `publish.spec.ts`. Echt plaatsen niet. | | |
| 5.6 | Kies **Nu plaatsen** en daarna annuleren. | Er wordt niets geplaatst zonder extra bevestiging. | `test_publish_api.py`, `publish.spec.ts` | | |
| 5.7 | Zet een clip van een Creative Commons-video klaar. | De bronvermelding staat er al in en je moet invullen wat je zelf toevoegt. | `test_publish_validation.py` | | |

Verwijder na afloop de testberichten.

## Fase 6: aanpassen

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 6.1 | Maak een kopie van een thema en verander kleuren en hoeken. Sla op en herstart de app. | Je ziet wijzigingen direct. Na de herstart staat het thema er nog. | `customise.spec.ts` | | |
| 6.2 | Exporteer het thema, verwijder het en importeer het weer. | Het thema is precies hetzelfde. | `customise.spec.ts`, `test_customise.py` | | |
| 6.3 | Kies een tekstkleur die bijna gelijk is aan de achtergrond. | De app waarschuwt en stelt een leesbare kleur voor. Een onleesbaar thema kun je niet opslaan. | `customise.spec.ts`, `themes.test.ts` | | |
| 6.4 | Zet je computer om van licht naar donker. | Met **Meegaan met je computer** wisselt de app mee. | Nee | | |
| 6.5 | Ga naar **Instellingen** → **Ondertitels**. Maak, exporteer en importeer een ondertitelstijl. Maak er een clip mee. | De clip heeft jouw stijl. | `customise.spec.ts`, `test_customise.py` | | |
| 6.6 | Zet de taal op English en loop alle schermen langs. | Alle teksten zijn Engels en passen op het scherm. | `i18n.test.ts` controleert of alle teksten bestaan | | |
| 6.7 | Doorloop Ontdekken, Projecten en Instellingen met alleen het toetsenbord. | Alles is bereikbaar. Je ziet steeds waar je bent. | `discover.spec.ts`, `publish.spec.ts`, deels | | |
| 6.8 | Zet "Minder beweging" aan in je systeem. | De app beweegt minder. | `discover.spec.ts`, met een nagebootste instelling | | |
| 6.9 | Open **Instellingen** → **Updates** met **Video's ophalen met yt-dlp** aan. Werk yt-dlp bij en klik op **Vorige versie**. | Beide lukken en de app toont de juiste versie. | `test_ytdlp_updates.py`, `customise.spec.ts` | | |

## Fase 7: documenten en privacy

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| 7.1 | Laat iemand zonder technische kennis met alleen de [handleiding](HANDLEIDING.md) een clip maken. | Dat lukt zonder hulp. Noteer waar diegene vastloopt. | Nee | | |
| 7.2 | Maak een foutrapport en lees het. | Er staan geen sleutels, titels, transcripttekst of mapnamen in. | `test_reports.py` | | |
| 7.3 | Bewaar een sleutel. Zoek hem in de datamap van TrendKnip. | De sleutel staat alleen in Sleutelhanger of Referentiebeheer, niet in een bestand. | `test_config.py`, met een nagebootste sleutelhanger | | |
| 7.4 | Kies voor het eerst een AI-dienst. | De app meldt vooraf dat de tekst naar buiten gaat. | `settings.spec.ts` | | |
| 7.5 | Klik bij **Instellingen** → **Trends** op **Alle YouTube-gegevens wissen**. | De lijst, bewaarde video's en gevolgde kanalen zijn weg. Projecten staan er nog. | `settings.spec.ts`, `test_discover_sync.py`, `test_backups.py` | | |

## Kwaliteitsdoelen

Zie [hoofdstuk 13.4](../SPECIFICATION.md#134-kwaliteitsdoelen-inference). Vul de gemeten waarde in. Meet met een stopwatch, drie keer, en neem de middelste waarde. Start de computer voor K1 en K2 niet steeds opnieuw, maar sla de eerste start na het installeren over.

| Nr. | Stappen | Doel | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| K1 | Dubbelklik op de app tot je het venster ziet. | Hooguit 3 seconden | Nee | | |
| K2 | Dubbelklik op de app tot je kunt klikken. | Hooguit 10 seconden, met zichtbare laadstatus | `smoke_installed.py` meet dit, maar keurt niet af | | |
| K3 | Open Ontdekken met een gevulde lijst, zonder internet. Het laden van miniaturen telt niet mee. | Hooguit 1 seconde | Nee | | |
| K4 | Bekijk de grootte van de installer. | Hooguit 500 MB | De bouw stopt als hij groter is | | |
| K5 | Exporteer een clip met de handklap. Bekijk hem beeld voor beeld in een videobewerker met geluidsgolf. | Beeld en geluid verschillen hooguit 80 milliseconden. Dat is ruim 2 beelden bij 30 per seconde. | `test_export_render.py` | | |
| K6 | Beëindig de app geforceerd tijdens **Kadreren** en start hem weer. | De taak gaat verder bij kadreren. Transcriberen gebeurt niet opnieuw. | `test_resume.py`, `test_pipeline_e2e.py` | | |

## Wat de automatische tests dekken

| Soort uit 13.5 | Waar |
|---|---|
| Unit | `backend/tests/`, `frontend/src/**/*.test.ts(x)` en de tests in `src-tauri/src/` |
| API | `test_security.py` loopt alle routes na zonder token. `test_rights.py` dekt de rechtenkeuze, `test_youtube_import.py` gelukt, geweigerd en geannuleerd. |
| Contract | `test_discover_client.py` en `test_publish_client.py`, met nagebootste antwoorden |
| Beeld | `test_export_render.py`, met echte export van gemaakte testvideo's |
| Interface | `frontend/e2e/`, in een gewone browser en niet in het venster van macOS of Windows |
| Installatie | `scripts/smoke_installed.py`, in de workflow "Desktop installers" |

## Wat een echte computer moet uitwijzen

Deze punten kwamen uit de controle van de code en zijn op Linux niet te beantwoorden.

| Nr. | Stappen | Verwacht | Automatisch | Mac | Win |
|---|---|---|---|---|---|
| E1 | Installeer en start de app op een Mac met macOS 13 of 14, als je die hebt. Maak een clip. | Waarschijnlijk start de verwerking niet `[inference]`: meegeleverde onderdelen zijn gemaakt voor macOS 14 en 15. Noteer wat er gebeurt. | Nee | | n.v.t. |
| E2 | Kijk met een netwerkmonitor, zoals LuLu of Wireshark, welke adressen de app opzoekt tijdens een analyse zonder AI. | Alleen adressen uit het [privacybeleid](PRIVACY.md#welke-dienst-wat-krijgt). Noteer verbindingen met `play.googleapis.com` en `events.data.microsoft.com`. | Nee | | |

## Uitslag

| | Mac | Windows |
|---|---|---|
| Alles akkoord | | |
| Punten die misgingen | | |
| Getest door en op | | |

Versie 1.0 is klaar als alle rijen op beide computers een ✓ hebben. Klopt een rij niet en accepteer je dat, schrijf dan de reden op in [BESLUITEN.md](BESLUITEN.md).
