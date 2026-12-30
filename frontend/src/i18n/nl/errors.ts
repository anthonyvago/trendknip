/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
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
