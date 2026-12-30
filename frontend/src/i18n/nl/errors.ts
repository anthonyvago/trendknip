/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Je sleutel is niet opgeslagen, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.invalid_settings': 'Deze instelling klopt niet. Controleer de waarde.',
  'error.source_not_found': 'Deze video staat niet meer in je projecten.',
  'error.rights_required': 'Kies eerst welk recht je hebt om deze video te gebruiken.',
  'error.file_required': 'Er is nog geen bestand bij deze video. Kies een bestand op je computer.',
  'error.confirm_large': 'Dit is een grote video. Bevestig dat je hem wilt ophalen.',
  'error.note_required': 'Vul in waaruit de toestemming van de maker blijkt.',
  'error.license_not_cc':
    'YouTube meldt voor deze video geen Creative Commons-licentie. Kies een ander recht.',
  'error.video_not_found':
    'Deze video staat niet meer in de feed. Werk de feed bij en probeer het opnieuw.',
  'error.file_present': 'Er is al een bestand bij deze video.',
  'error.file_mismatch':
    'Dit bestand heeft een andere lengte dan de video waar je clips uit komen. Kies het oorspronkelijke bestand.',
  'error.youtube_refused':
    'YouTube geeft deze video niet vrij om op te halen. Kies een bestand op je computer.',
  'error.video_private': 'Dit is een privévideo. Kies een bestand op je computer.',
  'error.video_members_only':
    'Deze video is alleen voor leden van het kanaal. Kies een bestand op je computer.',
  'error.video_unavailable':
    'Deze video is niet beschikbaar. Misschien is hij verwijderd of niet te zien in jouw land. Kies een bestand op je computer.',
  'error.video_drm': 'Deze video is beveiligd tegen kopiëren. Kies een bestand op je computer.',
  'error.video_age_restricted':
    'Deze video heeft een leeftijdsgrens en is daarom niet op te halen. Kies een bestand op je computer.',
  'error.video_is_live':
    'Deze uitzending is nog bezig of moet nog beginnen. Probeer het na afloop opnieuw of kies een bestand.',
  'error.download_failed':
    'De video ophalen is niet gelukt. Controleer je internetverbinding en probeer het opnieuw, of kies een bestand.',
  'error.update_failed':
    'De update is niet gelukt. De versie die je had blijft in gebruik. Probeer het later opnieuw.',
  'error.update_bad_hash':
    'De download was beschadigd en is niet geïnstalleerd. Probeer het opnieuw.',
  'error.update_test_failed':
    'De nieuwe versie werkt niet goed op deze computer. De versie die je had blijft in gebruik.',
  'error.no_previous_version': 'Er is geen vorige versie om naar terug te gaan.',
  'error.video_paid':
    'Voor deze video moet je betalen of YouTube Premium hebben. Kies een bestand op je computer.',
  'error.video_content_warning':
    'YouTube vraagt bij deze video eerst een bevestiging vanwege de inhoud. De app geeft die niet voor je. Kies een bestand op je computer.',
  'error.unsupported_format':
    'Dit soort bestand werkt hier niet. Kies een mp4, mov, mkv, webm, m4v, mp3, wav of m4a.',
  'error.unreadable_media':
    'Dit bestand is niet te openen. Misschien is het beschadigd of verplaatst. Kies een ander bestand.',
  'error.no_audio':
    'Dit bestand heeft geen geluid. Highlights zoeken gaat op spraak, dus kies een bestand met geluid.',
}

export default errors
