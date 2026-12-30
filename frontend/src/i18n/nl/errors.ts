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
  'error.https_required':
    'Dit adres begint met http, waardoor je sleutel leesbaar over internet gaat. Gebruik een adres dat met https begint.',
  'error.no_subscription':
    'Postiz kent je sleutel, maar je account heeft geen abonnement. Controleer dat in Postiz.',
  'error.postiz_error': 'Postiz heeft een storing. Probeer het later opnieuw.',
  'error.postiz_refused':
    'Postiz weigert dit bericht. Controleer de tekst en de instellingen van het kanaal.',
  'error.plan_limit':
    'Je Postiz-abonnement staat deze maand niet meer berichten toe. Kijk in Postiz wat je kunt doen.',
  'error.rate_limited':
    'Postiz neemt maar een beperkt aantal berichten per uur aan. Probeer het later opnieuw. Je video hoeft dan niet nog eens geüpload te worden.',
  'error.platform_failed':
    'Het platform heeft dit bericht geweigerd. Pas het aan of probeer het opnieuw.',
  'error.remote_missing':
    'Dit bericht staat niet meer in Postiz. Probeer opnieuw om het nog eens te maken.',
  'error.interrupted':
    'De app werd gesloten voordat dit bericht was verstuurd. Je kunt het veilig opnieuw proberen.',
  'error.unknown_outcome':
    'We weten niet zeker of dit bericht is geplaatst. Kijk in Postiz of op het platform voordat je het opnieuw plaatst.',
  'error.not_failed': 'Dit bericht is niet mislukt, dus opnieuw proberen is niet nodig.',
  'error.not_confirmed': 'Bevestig eerst dat je dit nu wilt plaatsen.',
  'error.forbidden_characters': 'YouTube staat de tekens < en > niet toe. Haal ze weg.',
  'error.file_too_large':
    'Deze video is groter dan 1 GB en past niet in Postiz. Maak de clip korter.',
  'error.duplicate': 'Deze clip is al onderweg naar dit kanaal, of hetzelfde bericht staat er al.',
  'error.attribution_not_shown':
    'Hier komt je tekst niet mee, dus de bronvermelding ook niet. Kies een andere manier van plaatsen.',
  'error.date_too_far': 'Je kunt tot een jaar vooruit plannen. Kies een eerdere datum.',
  'error.export_changed':
    'De video die je koos is weg, of de clip is daarna gewijzigd. Publiceer de clip opnieuw.',
  'error.already_published': 'Dit bericht staat al online. Verwijder het op het platform zelf.',
  'error.invalid_request':
    'Er staan tekens in de tekst die niet verstuurd kunnen worden. Typ dat stuk opnieuw.',
}

export default errors
