const shell = {
  'app.name': 'TrendKnip',

  'nav.label': 'Hoofdmenu',
  'nav.discover': 'Ontdekken',
  'nav.create': 'Maken',
  'nav.projects': 'Projecten',
  'nav.settings': 'Instellingen',
  'nav.version': 'Versie',

  'close.title': 'TrendKnip is nog bezig',
  'close.intro': 'Als je de app nu sluit:',
  'close.work.import':
    'Video’s toevoegen stopt. Wat nog niet is gekopieerd, moet je later opnieuw toevoegen. Je eigen bestanden blijven staan.',
  'close.work.create':
    'Het maken van video’s stopt. Na het openen van de app gaat het verder waar het was.',
  'close.work.analysis':
    'Het verwerken van je video stopt. Het gaat vanzelf verder als je de app weer opent.',
  'close.work.export': 'Het exporteren stopt. Dat moet je later zelf opnieuw starten.',
  'close.work.post':
    'Het versturen van je post stopt. Kijk later bij Publiceren of hij is aangekomen.',
  'close.work.model_download': 'De download stopt. Die kun je later opnieuw starten.',
  'close.work.voice': 'De app schrijft nog op wat je insprak. Die opname raak je kwijt.',
  'close.work.ytdlp_update': 'Het bijwerken van yt-dlp stopt. Je huidige versie blijft werken.',
  'close.work.other': 'Iets waar de app mee bezig is, stopt.',
  'close.background': 'Doorwerken in de achtergrond',
  'close.background.help':
    'In de achtergrond verdwijnt het venster en blijft het pictogram van TrendKnip zichtbaar. De app sluit vanzelf als alles klaar is.',
  'close.anyway': 'Toch sluiten',
  'close.cancel': 'Annuleren',
  'close.no_tray':
    'Doorwerken in de achtergrond kan niet op deze computer. Laat het venster open tot alles klaar is.',
  'tray.open': 'TrendKnip openen',
  'tray.failed': 'Bijwerken is gestopt. Klik om te herstellen',
  'tray.quit': 'TrendKnip afsluiten',

  'start.loading': 'De app wordt gestart…',
  'start.retry': 'Opnieuw proberen',
  'start.failed': 'Het onderdeel dat video verwerkt, is niet gestart.',
  'start.failed.exited':
    'Het onderdeel dat video verwerkt, is gestopt. Je projecten zijn bewaard. Start het opnieuw om verder te gaan.',
  'start.failed.timeout':
    'Starten duurt langer dan verwacht. Een virusscanner kan de eerste start vertragen. Probeer het opnieuw.',
  'start.failed.newer_data':
    'Een nieuwere versie van TrendKnip heeft je gegevens aangepast en deze versie kan ze niet lezen. Installeer de nieuwere versie opnieuw om verder te gaan. Je projecten zijn bewaard.',
  'start.backup': 'Een kopie van je gegevens van vóór de update staat hier: {file}',
  'start.failed.no_shell': 'Open TrendKnip via de app, niet in een browser.',

  'updates.installed': 'Geïnstalleerde versie: {version}',
  'updates.check': 'Nu controleren',
  'updates.checking': 'Controleren…',
  'updates.current': 'Je hebt de nieuwste versie.',
  'updates.available': 'Versie {version} is beschikbaar',
  'updates.download': 'Update downloaden',
  'updates.downloading': 'Update downloaden',
  'updates.install': 'Update installeren',
  'updates.installing': 'De update wordt geïnstalleerd. TrendKnip sluit en opent vanzelf weer.',
  'updates.busy': 'TrendKnip is nog bezig met:',
  'updates.region': 'Update van TrendKnip',
  'updates.button.download': 'Update {version} downloaden',
  'updates.button.downloading': 'Downloaden {percent}%',
  'updates.button.download_failed': 'Downloaden mislukt',
  'updates.button.install': 'Update {version} installeren',
  'updates.button.waiting': 'Wacht met installeren',
  'updates.button.installing': 'Installeren…',
  'updates.button.install_failed': 'Installeren mislukt',
  'updates.title': 'TrendKnip updaten',
  'updates.versions': 'Je hebt {current}. Nieuw: {next}.',
  'updates.whatIsNew': 'Wat is er nieuw',
  'updates.size': '{received} van {total}',
  'updates.downloading.help': 'Je kunt dit sluiten en verder werken. Het downloaden gaat door.',
  'updates.cancel': 'Downloaden annuleren',
  'updates.close': 'Sluiten',
  'updates.later': 'Later',
  'updates.retry': 'Opnieuw proberen',
  'updates.ready': 'Versie {version} staat klaar om te installeren.',
  'updates.ready.help': 'TrendKnip sluit, installeert de update en opent vanzelf weer.',
  'updates.busy.help': 'TrendKnip kan de update vanzelf installeren zodra dit klaar is.',
  'updates.wait': 'Installeren als het klaar is',
  'updates.waiting': 'TrendKnip installeert de update zodra dit klaar is:',
  'updates.waiting.help': 'TrendKnip sluit dan en opent vanzelf weer.',
  'updates.doNotWait': 'Niet vanzelf installeren',
  'updates.unknownWork':
    'We weten niet of TrendKnip nog bezig is. Daarom is er niets geïnstalleerd. Probeer het zo opnieuw.',
  'updates.work.import': 'Video’s toevoegen',
  'updates.work.create': 'Video’s maken',
  'updates.work.analysis': 'Highlights zoeken in je video’s',
  'updates.work.export': 'Clips exporteren',
  'updates.work.voice': 'Uitschrijven wat je hebt gezegd',
  'updates.work.post': 'Een bericht versturen',
  'updates.work.model_download': 'Een spraakmodel downloaden',
  'updates.work.ytdlp_update': 'yt-dlp bijwerken',
  'updates.work.other': 'Een andere taak',
  'updates.look': 'Zoeken naar updates',
  'updates.newest': 'Je hebt de nieuwste versie ({version}).',
  'updates.available.help': 'Gebruik de knop rechtsboven.',
  'updates.updated': 'TrendKnip is bijgewerkt naar {version}',
  'updates.updated.text': 'Je projecten en instellingen zijn er nog.',
  'updates.updated.close': 'Verder',
  'updates.error.offline':
    'Er is geen verbinding met internet. Controleer je verbinding en probeer het opnieuw.',
  'updates.error.disk_full':
    'Je computer heeft te weinig ruimte. Maak ruimte vrij en probeer het opnieuw. Je huidige versie blijft werken.',
  'updates.error.nothing_to_install': 'Er is intussen een andere update. Probeer het opnieuw.',
  'updates.error.not_configured': 'In deze versie zijn updates niet ingesteld.',
  'updates.error.check_failed':
    'Controleren lukt nu niet. Kijk of je internetverbinding werkt en probeer het later opnieuw.',
  'updates.error.download_failed': 'Downloaden is niet gelukt. Probeer het opnieuw.',
  'updates.error.bad_signature':
    'De update was beschadigd of niet te vertrouwen en is daarom niet geïnstalleerd. Je huidige versie blijft werken.',
  'updates.error.install_failed':
    'Installeren is mislukt. Je huidige versie blijft werken.',
  'updates.error.unknown': 'Er ging iets mis met de update. Probeer het later opnieuw.',
}

export default shell
