/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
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
}

export default errors
