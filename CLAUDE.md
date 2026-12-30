# TrendKnip

SPECIFICATION.md is leidend. Lees dat document volledig voordat je begint.

## Werkwijze

- Werk alle fasen uit hoofdstuk 14 op volgorde uit, van fase 0 tot en met fase 7.
- Maak per fase een eigen branch en pull request. Bouw de volgende fase voort op de vorige branch. Voeg pull requests niet zelf samen met `main`.
- Een fase is klaar als de acceptatiecriteria zijn gehaald. Kun je een criterium hier niet testen, meld dat dan in de pull request.
- Houd in `docs/VOORTGANG.md` bij wat af is, wat nog moet en wat de eigenaar moet testen.
- Wijk je af van de specificatie, pas dan eerst dat document aan in dezelfde pull request.
- Gebruik bij open besluiten het advies uit hoofdstuk 15.2 en meld dat. Stop en vraag het als een keuze geld kost, iets openbaar maakt of niet terug te draaien is.

## Regels

- YouTube-import met yt-dlp precies volgens 7.2 en pas in fase 4. Altijd achter de rechtenkeuze, zonder omzeilen van botcontroles of inlogmuren.
- Code en commentaar in het Engels. Teksten in de interface via i18n, Nederlands en Engels.
- Nooit sleutels, video's of modelbestanden in de repo.
- Overgenomen code: herkomst en licentie vermelden in `THIRD_PARTY_NOTICES.md`.
- Draai voor elke pull request lint, typecontrole en tests. Meld wat niet getest is.
- macOS en Windows zijn in een cloudsessie niet te testen. Zeg dat, en gebruik GitHub Actions. De repo is privé, dus macOS- en Windows-runners kosten tegoed: start ze alleen handmatig of bij een versietag.
