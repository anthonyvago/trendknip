# Automatisch kader: hoe goed werkt het?

De app kiest per moment wie er in beeld is en houdt het kader zo stil mogelijk. Dit document beschrijft de vaste testset waarmee we dat meten. De testset staat in `backend/tests/framing_scenes.py` en draait mee in CI.

## Hoe we meten

Elke scène is nagebootst: van elk gezicht staat vast waar het op elk moment is. De app krijgt wat de gezichtsherkenning zou melden, met ruis en gaten. Daarna vergelijken we het gekozen kader per beeldje met de echte positie. De scènes testen dus de keuzes van de app, niet de gezichtsherkenning zelf.

| Maat | Betekenis | Doel `[inference]` |
|---|---|---|
| In beeld | Deel van de tijd dat het gezicht van de spreker helemaal in beeld is | Minimaal 98%, met uitzonderingen hieronder |
| Starts | Hoe vaak het kader vanuit stilstand gaat bewegen | 0 bij wie zit, 1 per keer lopen |
| Versnelling | Hoogste versnelling, in kaderbreedtes per seconde² | Maximaal 2,0 |
| Gemiste montages | Shots die beginnen met een verkeerd kader | 0 |
| Hele beeld | Deel van de tijd dat het hele beeld klein in de clip staat | 0%, behalve als twee mensen tegelijk praten |

Uitzonderingen:

- Praten twee mensen om de beurt, dan is het doel 88%. Het kader wisselt een paar tienden van een seconde te vroeg of te laat.
- Zegt een voorbijganger of iemand op de achtergrond even iets, dan blijft het kader bij de hoofdpersoon. Het doel is daar 90% en 92%.

De precieze grens per scène staat in de testset. Elke scène draait met vijf verschillende soorten ruis.

## Resultaat

Vóór en **na** de verbetering van december 2026.

| Scène | In beeld | Starts | Versnelling | Gemiste montages | Hele beeld |
|---|---|---|---|---|---|
| Zit stil | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Beweegt licht heen en weer, 1080p | 100% → **100%** | 17 → **0** | 0,8 → **0,0** | 0 → **0** | 0% → **0%** |
| Hetzelfde, 4K | 100% → **100%** | 29 → **0** | 0,6 → **0,0** | 0 → **0** | 0% → **0%** |
| Hetzelfde, 720p | 100% → **100%** | 10 → **0** | 1,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Leunt af en toe opzij | 100% → **100%** | 3 → **0** | 1,1 → **0,0** | 0 → **0** | 0% → **0%** |
| Loopt, 1080p | 66% → **100%** | 1 → **1** | 1,3 → **0,5** | 0 → **0** | 0% → **0%** |
| Loopt, 4K | 29% → **100%** | 1 → **1** | 1,1 → **0,5** | 0 → **0** | 0% → **0%** |
| Loopt langzaam, 4K | 40% → **100%** | 1 → **1** | 1,1 → **0,4** | 0 → **0** | 0% → **0%** |
| Loopt, 720p | 100% → **100%** | 1 → **1** | 1,9 → **0,5** | 0 → **0** | 0% → **0%** |
| Loopt heen en weer | 73% → **100%** | 3 → **1** | 2,1 → **0,5** | 0 → **0** | 0% → **0%** |
| Rent | 41% → **99%** | 1 → **1** | 2,1 → **1,6** | 0 → **0** | 0% → **0%** |
| Rent, ver weg | 100% → **100%** | 0 → **1** | 0,0 → **1,4** | 0 → **0** | 100% → **0%** |
| Close-up | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Twee mensen praten om de beurt | 100% → **93%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 100% → **0%** |
| Twee mensen praten tegelijk | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 100% → **100%** |
| Twee mensen dicht bij elkaar, 1:1 | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Er is ook een luisteraar in beeld | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Snelle montage | 87% → **100%** | 0 → **0** | 0,0 → **0,0** | 3 → **0** | 10% → **0%** |
| Restje van een ander shot aan het begin | 6% → **100%** | 0 → **0** | 0,0 → **0,0** | 1 → **0** | 0% → **0%** |
| Kort tussenshot | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 75% → **0%** |
| Iemand loopt door het beeld | 8% → **92%** | 0 → **0** | 0,0 → **0,0** | 1 → **0** | 0% → **0%** |
| Klein gezicht op de achtergrond | 93% → **93%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |
| Even van opzij, tijdens het lopen | 100% → **100%** | 0 → **1** | 0,0 → **0,4** | 0 → **0** | 100% → **0%** |
| Even van opzij, naast een luisteraar | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 100% → **0%** |
| De spreker loopt weg | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 100% → **0%** |
| Staat op, staande video naar 1:1 | 94% → **100%** | 1 → **1** | 1,2 → **0,5** | 0 → **0** | 0% → **0%** |
| Een flits | 100% → **100%** | 3 → **0** | 0,6 → **0,0** | 0 → **0** | 0% → **0%** |
| Niemand in beeld | 100% → **100%** | 0 → **0** | 0,0 → **0,0** | 0 → **0** | 0% → **0%** |

Zelf opnieuw meten: `cd backend && uv run python tests/framing_scenes.py`.

## Hoe de app kiest

1. **Shots.** Elke montageovergang krijgt een eigen kader. Het kader schuift nooit door een overgang heen.
2. **Wie.** Mondbeweging telt alleen als er iets wordt gezegd, en weegt mee met hoe lang en hoe groot iemand in beeld is. Wisselen kost punten, dus een korte opmerking verandert niets. Is niet duidelijk wie er praat, dan toont de app iedereen.
3. **Bewegen.** De app kent de hele clip vooraf en zoekt de rustigste beweging die het gezicht in beeld houdt. Alle grenzen zijn een deel van het kader, dus 4K en 720p bewegen hetzelfde.

## Wat dit niet meet

- Of de gezichtsherkenning een gezicht vindt, bijvoorbeeld in het donker, met een mondkapje of van opzij.
- Of iemand die lacht of kauwt voor een spreker wordt aangezien.
- Echte opnames. Beoordeel daarvan zelf een paar clips, en kies **Zelf kiezen** als het kader niet klopt.
