/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
  'error.no_speech':
    'In deze video is geen spraak gevonden. Controleer of het geluid klopt, of kies een groter spraakmodel bij Instellingen.',
  'error.no_clips':
    'Er is geen geschikt fragment gevonden. Probeer een kortere minimale lengte of een andere methode bij Instellingen.',
  'error.model_missing':
    'Dit spraakmodel bestaat niet meer. Kies een ander model bij Instellingen.',
  'error.model_download_failed':
    'Het model kon niet worden gedownload. Controleer je internetverbinding en probeer het opnieuw.',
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
  'error.bad_theme':
    'Dit thema klopt niet. Controleer de waarden.',
  'error.bad_style':
    'Deze ondertitelstijl klopt niet. Controleer de waarden.',
  'error.builtin':
    'Dit onderdeel hoort bij de app en kun je niet veranderen. Maak eerst een kopie.',
  'error.wrong_file_type':
    'Dit bestand heeft niet de juiste extensie. Kies een TrendKnip-bestand of laat de voorgestelde extensie staan.',
  'error.file_missing':
    'Het bestand is niet gevonden. Misschien is het verplaatst. Kies het opnieuw.',
  'error.cannot_read':
    'Het bestand is niet te openen. Controleer of je er toegang toe hebt.',
  'error.cannot_write':
    'Opslaan op deze plek lukt niet. Kies een andere map of maak ruimte vrij.',
  'error.not_found':
    'Dit bestaat niet meer. Open het scherm opnieuw.',
}

export default errors
