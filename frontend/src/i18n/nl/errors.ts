/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
  'error.invalid_request':
    'De app kon dit niet verwerken. Controleer wat je hebt ingevuld en probeer het opnieuw.',
  'error.not_found': 'Dit bestaat niet meer. Ga terug en kies opnieuw.',
  'error.unsupported_format':
    'Dit soort bestand werkt niet. Kies een video (mp4, mov, mkv, webm, m4v) of geluid (mp3, wav, m4a).',
  'error.unreadable_media':
    'Dit bestand is niet te lezen. Misschien is het beschadigd. Probeer een ander bestand.',
  'error.no_audio':
    'In deze video zit geen geluid. De app heeft spraak nodig om highlights te vinden. Kies een video met geluid.',
  'error.bad_subtitles':
    'Dit ondertitelbestand is niet te lezen. Kies een ander .srt-bestand, of ga verder zonder.',
  'error.not_ready': 'De video wordt nog klaargemaakt. Probeer het zo opnieuw.',
  'error.bad_range': 'Deze clip kan hier niet beginnen of eindigen. Kies een ander woord.',
  'error.unknown_style': 'Deze ondertitelstijl bestaat niet meer. Kies een andere stijl.',
  'error.folder_unavailable':
    'De exportmap is niet bereikbaar. Sluit de schijf aan, of kies een andere map bij Exportopties.',
  'error.no_speech':
    'In deze video is geen spraak gevonden. Controleer of het geluid klopt, of kies een groter spraakmodel bij Instellingen.',
  'error.no_clips':
    'Er is geen geschikt fragment gevonden. Probeer een kortere minimale lengte of een andere methode bij Instellingen.',
  'error.model_missing':
    'Dit spraakmodel bestaat niet meer. Kies een ander model bij Instellingen.',
  'error.model_download_failed':
    'Het model kon niet worden gedownload. Controleer je internetverbinding en probeer het opnieuw.',
  'error.ai_notice_required':
    'De tekst van je video gaat naar een AI-dienst. Lees bij Instellingen, onder Highlights kiezen, wat dat betekent.',
  'error.cloud_model':
    'Dit model draait op de servers van Ollama, dus de tekst van je video zou je computer verlaten. Kies een model zonder cloud in de naam.',
  'error.ai_no_key':
    'Er is nog geen sleutel ingesteld voor deze AI-dienst. Voeg die toe bij Instellingen, of kies Zonder AI.',
  'error.ai_bad_key':
    'De AI-dienst accepteert je sleutel niet. Controleer de sleutel bij Instellingen.',
  'error.ai_rate_limited':
    'Je limiet of tegoed bij de AI-dienst is op. Wacht even, vul je tegoed aan of kies een andere methode.',
  'error.ai_unreachable':
    'De AI-dienst is niet bereikbaar. Controleer je internetverbinding. Gebruik je Ollama, kijk dan of het draait.',
  'error.ai_model_missing':
    'Er is geen AI-model gekozen, of het gekozen model bestaat niet meer. Kies een model bij Instellingen.',
  'error.ai_refused':
    'De AI-dienst wil deze video niet beoordelen. Probeer een andere dienst of kies Zonder AI.',
  'error.ai_bad_answer':
    'Het AI-model gaf geen bruikbaar antwoord. Probeer het opnieuw of kies een ander model.',
  'error.media_missing':
    'Het videobestand is niet meer te vinden. Voeg de video opnieuw toe.',
  'error.disk_full':
    'Je schijf is vol. Maak ruimte vrij en probeer het opnieuw.',
  'error.ffmpeg_failed':
    'De video kon niet worden verwerkt. Misschien is het bestand beschadigd. Probeer een ander bestand.',
  'error.internal':
    'Er ging iets mis in de app. Probeer het opnieuw. Blijft het gebeuren, maak dan een foutrapport.',
  'error.job_not_found':
    'Deze analyse bestaat niet meer.',
  'error.source_not_found':
    'Deze video bestaat niet meer. Voeg de video opnieuw toe.',
  'error.job_not_active':
    'Deze analyse is al klaar of gestopt.',
  'error.job_active':
    'Deze analyse loopt nog. Wacht tot die klaar is, of stop die eerst.',
  'error.busy':
    'Dit is nu in gebruik. Wacht tot de analyse klaar is en probeer het opnieuw.',
  'error.crashed':
    'De app stopte twee keer tijdens deze analyse. Kies bij Instellingen een kleiner spraakmodel of zet de videokaart uit, en probeer het opnieuw.',
  'error.ai_model_unusable':
    'Dit AI-model werkt niet op deze computer. Vaak is er te weinig geheugen. Kies bij Instellingen een kleiner model.',
  'error.invalid_key':
    'In deze sleutel staan tekens die er niet in horen. Kopieer de sleutel opnieuw en plak hem hier.',
  'error.faces_unavailable':
    'De app kan nu geen gezichten zoeken, dus het kader staat in het midden. Controleer je internetverbinding en open de clip opnieuw, of kies zelf een kader.',
}

export default errors
