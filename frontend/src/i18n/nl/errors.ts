/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',

  // Discover
  'error.offline':
    'Je bent offline. Kijk of je internetverbinding werkt en probeer het opnieuw.',
  'error.quota_exceeded': 'De zoekacties van vandaag zijn op. Morgen kan bijwerken weer.',
  'error.key_missing': 'Zonder YouTube-sleutel kan de lijst niet bijwerken.',
  'error.key_invalid':
    'YouTube accepteert je sleutel niet. Controleer de sleutel of maak een nieuwe.',
  'error.api_not_enabled':
    'Je sleutel klopt, maar de YouTube Data API staat nog uit in Google Cloud. Zet die aan en probeer het opnieuw.',
  'error.youtube_error': 'YouTube geeft nu geen bruikbaar antwoord. Probeer het later opnieuw.',
  'error.chart_not_found':
    'YouTube heeft geen lijst met populaire video’s voor dit land en deze categorie. Kies een andere combinatie.',
  'error.channel_not_found': 'Dit kanaal is niet gevonden. Controleer de link of de naam met @.',
  'error.too_many_topics':
    'Zoveel onderwerpen passen niet binnen het aantal zoekacties per dag. Pauzeer een onderwerp of werk minder vaak bij.',
  'error.invalid_source': 'Vul een zoekterm van een of meer woorden in.',
  'error.source_not_found': 'Dit onderdeel bestaat niet meer. Open het scherm opnieuw.',
  'error.video_not_found': 'Deze video staat niet meer in je lijst.',
  'error.bad_cursor':
    'De lijst is intussen veranderd. Kies “Alles” om hem opnieuw te laden.',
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
  'error.job_not_active':
    'Deze analyse is al klaar of gestopt.',
  'error.job_active':
    'Deze analyse loopt nog. Wacht tot die klaar is, of stop die eerst.',
  'error.busy':
    'Dit is nu in gebruik. Wacht tot de analyse klaar is en probeer het opnieuw.',
}

export default errors
