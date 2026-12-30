/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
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
  'error.busy':
    'Er loopt nog een taak. Probeer het opnieuw zodra die klaar is.',
}

export default errors
