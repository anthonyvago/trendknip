# Installers bouwen

Een macOS-installer bouw je op een Mac, een Windows-installer op Windows. GitHub Actions doet beide. Je hebt dus zelf geen Mac en Windows-pc nodig.

## Eenmalig instellen

**Kan later.** Zonder deze stappen bouwen de installers ook. De app meldt dan dat updates niet zijn ingesteld.

1. Maak op je eigen computer het sleutelpaar voor updates. Kies een wachtwoord als daarom wordt gevraagd.

   ```bash
   npx @tauri-apps/cli@2.13.1 signer generate -w ~/trendknip-updater.key
   ```

2. Bewaar `trendknip-updater.key` en het wachtwoord in je wachtwoordkluis. Zet ze nooit in de repo of in een chat. **Zonder deze sleutel kunnen bestaande installaties geen updates meer krijgen.**
3. Ga op GitHub naar **Settings**, **Secrets and variables**, **Actions** en vul in:

| Tabblad | Naam | Waarde |
|---|---|---|
| Secrets | `TAURI_SIGNING_PRIVATE_KEY` | Inhoud van `trendknip-updater.key` |
| Secrets | `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` | Het wachtwoord |
| Variables | `TRENDKNIP_UPDATE_PUBKEY` | Inhoud van `trendknip-updater.key.pub` |
| Variables | `TRENDKNIP_UPDATE_URL` | Adres van `latest.json`, met `{channel}` erin |
| Variables | `TRENDKNIP_DOWNLOAD_URL` | Adres van de map met installers, met `{version}` erin |

De app vervangt `{channel}` door `stable` of `beta`. Beide adressen moeten zonder inloggen werken. Deze repo is privé, dus daarvoor is een aparte openbare repo nodig ([besluit B2](../SPECIFICATION.md#15-besluiten)). Bijvoorbeeld:

```
TRENDKNIP_UPDATE_URL    https://github.com/<eigenaar>/<releases-repo>/releases/download/{channel}/latest.json
TRENDKNIP_DOWNLOAD_URL  https://github.com/<eigenaar>/<releases-repo>/releases/download/v{version}
```

De openbare repo heeft dan een vaste release `stable` en een vaste release `beta`, met alleen `latest.json` erin.

## Installers laten bouwen

1. Ga op GitHub naar **Actions**, **Desktop installers**, **Run workflow**. De knop verschijnt pas als de workflow in `main` staat.
2. Kies de branch en het platform: `both`, `macos` of `windows`.
3. De installers staan na afloop onderaan de run, 7 dagen lang.

De workflow test elke installer ook: installeren, starten, afsluiten, een crash, over een bestaande versie installeren en verwijderen.

### Kosten

De workflow start nooit vanzelf bij een pull request. In een privérepo kost macOS $0,062 en Windows $0,010 per minuut na het tegoed ([hoofdstuk 4.4](../SPECIFICATION.md#44-bouwen-met-github-actions)). Bij 25 minuten macOS en 30 minuten Windows is dat ongeveer $1,85 per keer `[inference]`. De echte duur is nog niet gemeten.

## Een versie uitbrengen

1. Zet het nieuwe versienummer in alle bestanden: `python3 scripts/set_version.py 1.2.0`
2. Schrijf eventueel de tekst voor het updatescherm in `docs/releases/1.2.0.md`.
3. Voeg dit samen met `main` en zet er een tag op: `git tag v1.2.0 && git push origin v1.2.0`
4. De workflow maakt een **conceptrelease** met de installers en `latest.json`. Alleen mensen met toegang tot de repo zien die.
5. Test de installers zelf. Zet daarna alle bestanden in release `v1.2.0` van de openbare repo en als laatste `latest.json` in `stable`, `beta` of allebei. Pas dan zien gebruikers de update.

Een update die gebruikers al hebben, haal je niet terug. Zit er een fout in, breng dan een hogere versie uit.

## Zelf bouwen

| | macOS (Apple Silicon) | Windows (x64) |
|---|---|---|
| Nodig | uv, Node 22, Rust, Xcode Command Line Tools | uv, Node 22, Rust, Visual Studio Build Tools met C++, Git Bash |
| Bouwen | `scripts/build_macos.sh` | `scripts/build_windows.sh` |
| Testen | `uv run --no-project --python 3.12 scripts/smoke_installed.py build/artifacts/TrendKnip_<versie>_aarch64.dmg` | `uv run --no-project --python 3.12 scripts/smoke_installed.py build/artifacts/TrendKnip_<versie>_x64-setup.exe` |

Het resultaat staat in `build/artifacts/`. De bouw stopt als een download niet klopt of als de installer groter is dan 500 MB. De test stopt als TrendKnip al is geïnstalleerd.

De app is niet ondertekend door Apple of Microsoft ([besluit B3](../SPECIFICATION.md#15-besluiten)). Bij de eerste start geeft het systeem dus een waarschuwing. `build_macos.sh` kan al wel met een Developer ID ondertekenen en notariseren. Zet daarvoor `APPLE_SIGNING_IDENTITY`, `APPLE_API_KEY`, `APPLE_API_ISSUER` en `APPLE_API_KEY_PATH`. De workflow gebruikt dit nog niet.

## Wat is getest

| Onderdeel | Status |
|---|---|
| Starten, afsluiten en een crash van de app op Linux | Getest, ook in CI met `scripts/test_shell_linux.sh` |
| Opruimen door de Windows-installer | Getest met Wine en lege testbestanden: oude bestanden weg, gebruikersdata blijft |
| Achtergrondprocessen stoppen door de Windows-installer | Niet getest, Wine heeft geen PowerShell |
| Bouwen en installeren op een echte Mac en op Windows | Niet getest. Start daarvoor de workflow. |
| Een update vanuit de app op macOS en Windows | Niet getest. De workflow test alleen opnieuw installeren. |
| Ondertekenen en notariseren bij Apple | Niet getest |
