/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
}

export default errors
