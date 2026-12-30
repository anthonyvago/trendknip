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
  'error.source_not_found': 'Deze bron bestaat niet meer. Open dit venster opnieuw.',
  'error.video_not_found': 'Deze video staat niet meer in je lijst.',
  'error.bad_cursor':
    'De lijst is intussen veranderd. Kies “Alles” om hem opnieuw te laden.',
}

export default errors
