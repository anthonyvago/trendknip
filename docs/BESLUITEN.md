# Besluiten

Bijgewerkt op 30 december 2026. De achtergrond staat in [SPECIFICATION.md, hoofdstuk 15](../SPECIFICATION.md#15-besluiten).

Voor eigen gebruik kun je met deze besluiten verder. **Voor een openbare release moet je eerst de [open punten](#regelen-voor-een-openbare-release) regelen.**

## Genomen besluiten

| Nr. | Besluit | Datum | Genomen door | Reden |
|---|---|---|---|---|
| **B1** | De app haalt een YouTube-video op met yt-dlp, na een rechtenkeuze per video. Dit staat standaard uit. Een eigen bestand kiezen kan altijd. | 30 december 2026 | Eigenaar | Het makkelijkst in gebruik. Bekend en aanvaard: dit botst met de voorwaarden van YouTube, ook bij Creative Commons, en kan de API-toegang kosten `[inference]`. |
| **B2** | De repo is privé. Dit is voorlopig. | 30 december 2026 | Eigenaar | Privé kan later openbaar worden, andersom is lastiger. Voor updates is wel een openbare plek nodig. |
| **B3** | Geen ondertekening door Apple of Microsoft. | 30 december 2026 | Advies uit 15.2 gevolgd, volgens de werkafspraken | Voor eigen gebruik is dit genoeg en het kost niets. Gevolg: beide systemen waarschuwen bij de eerste start. |
| **B4** | Postiz Cloud is de standaardkeuze. Een eigen server kan ook. | 30 december 2026 | Advies uit 15.2 gevolgd, volgens de werkafspraken | Met een eigen server heb je eigen apps bij TikTok en Google nodig. Zolang TikTok die niet heeft gecontroleerd, blijven berichten privé. |
| **B5** | De naam is TrendKnip. | 30 december 2026 | Eigenaar | Zoeken op naam gaf geen GitHub-repo's. Domeinen en merken zijn niet gecontroleerd. |

**B3 en B4 kun je nog wijzigen.** B3 kost geld zodra je wel ondertekent. B4 is een instelling in de app, dus iedere gebruiker kan zelf kiezen. Een abonnement op Postiz sluit je zelf af. Bekijk eerst de prijs.

### Gevolg van B3 dat nog niet in de specificatie staat

Op Windows 11 kan **Smart App Control** aanstaan. Dat [blokkeert bestanden zonder handtekening](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation), tenzij ze een goede reputatie hebben. De gebruiker [kan geen uitzondering maken voor één app](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003). Op zo'n pc werkt "Toch uitvoeren" dus niet `[inference]`. De handleiding legt dit uit. Voor andere gebruikers is dit een extra reden om Windows ook te ondertekenen `[inference]`.

### Andere keuzes

| Keuze | Datum | Reden |
|---|---|---|
| Een eigen app op een kleine basis, in plaats van AutoClip Desktop gebruiken of forken | 30 december 2026 | Overzichtelijk en volledig aanpasbaar. Zie [hoofdstuk 1.1](../SPECIFICATION.md#11-bestaande-alternatieven). |
| De code valt onder de MIT-licentie | 30 december 2026 | Zo stond het als voorstel in de README. De overgenomen code is ook MIT. |

## Regelen voor een openbare release

Openbaar betekent: zodra iemand buiten je eigen huishouden of bedrijf de app kan downloaden `[inference]`.

### Moet klaar zijn

| | Punt | Waarom | Wat je doet |
|---|---|---|---|
| ☐ | **yt-dlp heroverwegen (B1)** | YouTube verbiedt API-clients om [zonder schriftelijke goedkeuring video's te downloaden](https://developers.google.com/youtube/terms/developer-policies) (III.E.1). Je mag anderen daar ook niet toe aanzetten of in staat stellen. Bij een openbare app raakt dit alle gebruikers. | Kies: module verwijderen, of goedkeuring vragen aan YouTube. Advies `[inference]`: verwijder de module uit de openbare versie. Een bestand kiezen blijft dan werken. |
| ☐ | **"Eén project per client" navragen bij YouTube** | De regels eisen [precies één API-project per API-client](https://developers.google.com/youtube/terms/developer-policies) (III.D.1). Bij TrendKnip maakt elke gebruiker een eigen project en sleutel. Letterlijk gelezen past dat niet `[inference]`. Eén gedeelde sleutel mag ook niet in een open-sourceproject staan. | Leg de opzet schriftelijk voor aan YouTube en bewaar het antwoord. |
| ☐ | **Openbare plek voor updates (B2)** | De app haalt updates op zonder in te loggen. Dat kan niet uit een privérepo. | Maak een aparte openbare repo voor releases, of maak deze repo openbaar. Zie [BOUWEN.md](BOUWEN.md#eenmalig-instellen). Openbaar maken is niet echt terug te draaien: anderen kunnen dan al een kopie hebben. |
| ☐ | **Sleutelpaar voor updates** | Zonder geldige handtekening installeert de app geen update. Raak je de sleutel kwijt, dan krijgen bestaande gebruikers geen updates meer `[inference]`. | Maak het sleutelpaar en bewaar een reservekopie in je wachtwoordkluis. |
| ☐ | **Ondertekening (B3)** | Anderen vertrouwen een app met waarschuwingen terecht minder. Een deel van de Windows 11-pc's houdt de app helemaal tegen. | Mac: Apple Developer Program, $99 per jaar. Windows: vergelijk de opties in [hoofdstuk 4.3](../SPECIFICATION.md#43-ondertekening). Dit kost geld, dus de eigenaar beslist. |
| ☐ | **Merk en domein controleren (B5)** | Alleen de naam op GitHub is bekeken. Een bestaand merk kan je dwingen de naam te wijzigen. | Zoek de naam op in de merkenregisters van de landen waar je de app aanbiedt, zoals het BOIP en EUIPO, en kijk of het domein vrij is. Vraag bij een treffer een merkenadviseur. |
| ☐ | **Privacybeleid laten controleren** | De tekst is niet door een jurist bekeken en er staat geen contactadres in. | Laat [PRIVACY.md](PRIVACY.md) toetsen en vul een contactadres in. Gebruik liever geen privéadres. |
| ☐ | **Bewaartermijn van YouTube-gegevens** | De regels noemen 30 dagen (III.E.4). Een project bewaart de titel en link langer. Ook een reservekopie van de database kan oudere gegevens bevatten. | Laat toetsen of een project de titel mag houden. Los de reservekopieën op in de code. |
| ☐ | **Testplan afronden** | macOS en Windows zijn tijdens de bouw niet op echte computers getest. | Loop [TESTPLAN.md](TESTPLAN.md) helemaal na op een Mac en een Windows-pc. |

### Later opnieuw bekijken

| Wanneer | Punt |
|---|---|
| Vóór 12 oktober 2027 | Blijft Windows 10 ondersteund? Dan stoppen de verlengde beveiligingsupdates voor consumenten. Zie [hoofdstuk 4.1](../SPECIFICATION.md#41-ondersteunde-systemen). |
| Bij elke release | Zijn de regels en prijzen van YouTube, Postiz, TikTok, Apple en Microsoft veranderd? |
| Als Postiz Cloud niet bevalt | Is een eigen server (B4) de moeite waard, met eigen apps bij TikTok en Google? |

## Een besluit toevoegen

Zet het besluit in de tabel met een nummer, datum en reden. Verandert daardoor de specificatie, pas die dan in dezelfde pull request aan.
