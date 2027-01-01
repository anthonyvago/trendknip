/** One entry per error code of the backend: what went wrong and what the user can do. */
const errors = {
  'error.unknown': 'Er ging iets mis. Probeer het opnieuw.',
  'error.backend_unreachable':
    'De app krijgt geen antwoord van het onderdeel dat video verwerkt. Start de app opnieuw als dit blijft gebeuren.',
  'error.keyring_unavailable':
    'Er is niets gewijzigd, omdat de sleutelhanger van je computer niet beschikbaar is. Ontgrendel die en probeer het opnieuw.',
  'error.address_changed':
    'Het adres is intussen gewijzigd. Kijk voor welke server de sleutel is en plak hem opnieuw.',
  'error.address_missing': 'Vul eerst het adres van de server in.',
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
  'error.video_not_found':
    'Deze video staat niet meer in de feed. Werk de feed bij en probeer het opnieuw.',
  'error.bad_cursor':
    'De lijst is intussen veranderd. Kies “Alles” om hem opnieuw te laden.',
  'error.invalid_request':
    'De app kon dit niet verwerken. Controleer wat je hebt ingevuld en probeer het opnieuw.',
  'error.not_found': 'Dit bestaat niet meer. Ga terug en kies opnieuw.',
  'error.cancelled': 'Dit is geannuleerd.',
  'error.already_added': 'Dit bestand staat al bij je projecten.',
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
    'Er is geen sterk moment gevonden, dus krijg je ook geen saaie clips. Probeer een video met een verhaal, een vraag of duidelijk advies. Bij Instellingen kun je een AI-dienst of een kortere minimale lengte kiezen.',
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
    'De AI-dienst is niet bereikbaar. Controleer je internetverbinding en probeer het opnieuw.',
  'error.ai_ollama_unreachable':
    'Ollama op {address} antwoordt niet. Zet die computer aan, start Ollama en probeer het opnieuw.',
  'error.ai_model_missing':
    'Er is geen AI-model gekozen, of het gekozen model bestaat niet meer. Kies een model bij Instellingen.',
  'error.ai_refused':
    'De AI-dienst wil deze video niet beoordelen. Probeer een andere dienst of kies Zonder AI.',
  'error.ai_bad_answer':
    'Het AI-model gaf geen bruikbaar antwoord. Probeer het opnieuw of kies een ander model.',
  'error.media_missing':
    'Het videobestand is niet meer te vinden. Voeg de video opnieuw toe.',
  'error.batch_disk_full':
    'Er is niet genoeg ruimte voor al deze clips. Maak ruimte vrij, of exporteer ze een voor een.',
  'error.disk_full':
    'Je schijf is vol. Maak ruimte vrij en probeer het opnieuw.',
  'error.disk_full.space':
    'Niet genoeg ruimte op je schijf. Nodig: {needed}. Vrij: {free}. Maak ruimte vrij en probeer het opnieuw.',
  'error.batch_disk_full.space':
    'Niet genoeg ruimte voor al deze clips. Nodig: {needed}. Vrij: {free}. Maak ruimte vrij, of exporteer ze een voor een.',
  'error.disk_full.storage': 'Opslag bekijken',
  'error.create_failed':
    'De app kon deze video niet in elkaar zetten. Je verhaal is bewaard. Probeer het opnieuw. Blijft het misgaan, maak dan een foutrapport.',
  'error.export_failed':
    'Deze clip kon niet worden geëxporteerd. Je video en je aanpassingen zijn veilig. Probeer het opnieuw. Blijft het misgaan, maak dan een foutrapport.',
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
    'Dit wordt nu gebruikt, door een analyse of een update. Wacht even en probeer het opnieuw.',
  'error.rights_required': 'Kies eerst welk recht je hebt om deze video te gebruiken.',
  'error.file_required': 'Er is nog geen bestand bij deze video. Kies een bestand op je computer.',
  'error.confirm_large': 'Dit is een grote video. Bevestig dat je hem wilt ophalen.',
  'error.note_required': 'Vul in waaruit de toestemming van de maker blijkt.',
  'error.license_not_cc':
    'De website meldt voor deze video geen Creative Commons-licentie. Kies een ander recht.',
  'error.file_present': 'Er is al een bestand bij deze video.',
  'error.file_mismatch':
    'Dit bestand heeft een andere lengte dan de video waar je clips uit komen. Kies het oorspronkelijke bestand.',
  'error.youtube_paused':
    'YouTube weigerde net een video. Daarom vraagt de app er pas om {time} weer een op. Kies een bestand op je computer, of probeer het daarna opnieuw.',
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
  'error.crashed':
    'De app stopte twee keer tijdens deze analyse. Kies bij Instellingen een kleiner spraakmodel of zet de videokaart uit, en probeer het opnieuw.',
  'error.ai_model_unusable':
    'Ollama kan dit AI-model niet draaien. Vaak heeft de computer met Ollama te weinig geheugen. Kies bij Instellingen een kleiner model. In het logboek van Ollama staat meer.',
  'error.ai_model_slow':
    'Het AI-model doet te lang over een antwoord. Kies bij Instellingen een kleiner model, of gebruik Ollama op een snellere computer.',
  'error.ai_ollama_settings':
    'Twee instellingen van Ollama passen niet bij elkaar. Zet in Ollama OLLAMA_FLASH_ATTENTION op 1, start Ollama opnieuw en probeer het daarna hier nog eens.',
  'error.invalid_key':
    'In deze sleutel staan tekens die er niet in horen. Kopieer de sleutel opnieuw en plak hem hier.',
  'error.bad_address':
    'Dit adres klopt niet. Een adres begint met https:// en bevat geen naam of wachtwoord.',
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
  'error.framing_failed':
    'De app stopte twee keer terwijl hij gezichten zocht in deze clip. Het kader staat daarom in het midden. Kies zelf een kader als dat beter is.',
  'error.faces_unavailable':
    'De app kan nu geen gezichten zoeken, dus het kader staat in het midden. Controleer je internetverbinding en open de clip opnieuw, of kies zelf een kader.',

  // Links
  'error.module_off':
    'Video’s van internet ophalen staat uit. Zet het aan, of kies een bestand op je computer.',
  'error.bad_link':
    'Dit is geen link naar een video op internet. Kopieer het hele adres uit de browser. Het begint met https://.',
  'error.link_not_supported':
    'De app kan op deze pagina geen video vinden. Controleer de link, of kies een bestand op je computer.',
  'error.link_is_playlist':
    'Deze link hoort bij een lijst of kanaal. Open één video en kopieer die link.',
  'error.link_busy':
    'Er wordt al een andere link opgezocht. Wacht even en probeer het opnieuw.',
  'error.site_unreachable':
    'Deze website is niet bereikbaar. Controleer de link en je internetverbinding.',
  'error.license_changed':
    'De website noemt nu een andere licentie dan toen je de link opzocht. Kies opnieuw welk recht je hebt.',
  'error.link_expired':
    'Dit is te lang geleden opgezocht. Kies “Andere link gebruiken” en zoek de video opnieuw op.',
  'error.site_refused':
    'Deze website geeft de video niet vrij. Kies een bestand op je computer.',
  'error.logo_not_png':
    'Dit is geen PNG-bestand. Sla je logo op als PNG en kies het opnieuw.',
  'error.logo_too_large':
    'Dit bestand is te groot. Kies een PNG van hooguit 10 MB en 25 miljoen beeldpunten.',
  'error.logo_damaged':
    'Deze PNG is beschadigd of niet compleet. Sla je logo opnieuw op en probeer het nog eens.',
  'error.microphone_denied':
    'TrendKnip mag de microfoon niet gebruiken. Zet dat aan bij de privacy-instellingen van je computer, onder Microfoon. Je kunt ook een geluidsbestand kiezen.',
  'error.microphone_missing':
    'De app vindt geen microfoon. Sluit er een aan, of kies een geluidsbestand.',
  'error.microphone_busy':
    'De microfoon doet het niet. Misschien gebruikt een ander programma hem. Sluit dat en probeer het opnieuw, of kies een geluidsbestand.',
  'error.microphone_failed': 'Opnemen lukt niet op deze computer. Kies een geluidsbestand.',
  'error.voice_too_long':
    'Dit duurt te lang. Een opname of geluidsbestand mag hoogstens 2 minuten zijn.',
  'error.voice_silent':
    'Er is niets te horen in dit geluid. Controleer of je de goede microfoon gebruikt.',
  'error.voice_missing':
    'Een opname van je stem is weg. Haal die uit de clip of neem hem opnieuw op.',
  'error.voice_words_failed': 'Het lukte niet om op te schrijven wat je zei.',
  'error.voice_stopped': 'Dit stopte omdat de app sloot. Neem het opnieuw op.',

  // Videos from a prompt
  'error.story_too_alike':
    'Dit verhaal bleef te veel lijken op een van de andere. Probeer het opnieuw, of schrijf het zelf.',
  'error.story_unusable':
    'De AI schreef drie keer iets waar geen video van te maken is. Probeer het opnieuw, of kies een ander model.',
  'error.story_unsuitable':
    'Het verhaal was niet geschikt voor een breed publiek. Verander je opdracht een beetje en probeer het opnieuw.',
  'error.prompt_empty':
    'Typ eerst wat voor video je wilt.',
  'error.prompt_unsuitable':
    'Hier maakt de app geen video van. Kies een onderwerp dat ook voor kinderen geschikt is, zonder echte personen.',
  'error.ad_needs_name':
    'Hoe heet het? Zet de naam tussen aanhalingstekens in je opdracht, zoals: voor mijn bedrijf "De Korenaar".',
  'error.ad_needs_what':
    'Wat doet het, en voor wie? Voeg één zin toe aan je opdracht, zoals: wij repareren fietsen aan huis.',
  'error.ad_needs_when':
    'Wanneer is het? Zet de dag in je opdracht, zoals: op zaterdag 6 juni om 14.00 uur.',
  'error.writer_missing':
    'Kies eerst een AI die het verhaal schrijft, of schrijf het zelf.',
  'error.voice_model_missing':
    'De stem staat nog niet op je computer. Probeer het opnieuw, dan downloadt de app hem.',
  'error.voice_failed':
    'Het voorlezen is mislukt. Probeer het opnieuw, of kies een andere stem.',
  'error.footage_missing': 'Je hebt nog geen video’s toegevoegd, of ze zijn er niet meer.',
  'error.footage_too_short': 'Deze video is korter dan 3 seconden. Kies een langere.',
  'error.too_much_footage': 'De lijst is vol. Haal er eerst een video af.',
  'error.no_picture': 'Dit bestand heeft alleen geluid. Kies een video.',
  'error.ai_image_no_key': 'Hiervoor is een sleutel van OpenAI of Google nodig, waarbij je per plaatje betaalt.',
  'error.ai_video_no_key': 'Hiervoor is een sleutel voor Google Gemini nodig, waarbij je per seconde video betaalt.',
  'error.pictures_missing':
    'Er is nog geen bron met echt beeld. Koppel Pixabay, dat gratis is, bij Instellingen, Video’s uit een opdracht, en probeer het opnieuw. Of vraag om een getekende video.',
  'error.picture_none': 'Hiervoor is geen echt beeld gevonden. Beschrijf in een paar Engelse woorden wat er te zien moet zijn.',
  'error.ai_image_unverified': 'OpenAI wil je account controleren voordat het plaatjes maakt. Dat doe je op hun website.',
  'error.picture_refused': 'De dienst wil dit plaatje niet maken. Pas de beschrijving aan.',
  'error.voice_none':
    'Deze computer heeft geen stem voor deze taal. Voeg er op Windows een toe bij Instellingen, Tijd en taal, Spraak. Op een Mac: Systeeminstellingen, Toegankelijkheid. Of kies je eigen stem en lees het verhaal zelf voor.',
  'error.story_too_long':
    'Deze tekst is te lang voor één video. Maak hem korter, of verdeel hem over meer video’s.',
  'error.story_missing':
    'Er is nog geen verhaal. Wacht erop, of schrijf het zelf.',
  'error.cost_not_accepted':
    'Dit kost geld en daar ging je nog niet mee akkoord. Probeer het opnieuw, dan vraagt de app het eerst.',
  'error.too_many_videos':
    'Er passen hooguit tien video’s bij elkaar. Begin een nieuwe opdracht voor meer.',
  'error.stock_no_key':
    'Pexels of Pixabay heeft een gratis sleutel nodig. Vul hem in bij Instellingen, Video’s uit een opdracht.',
  'error.stock_key_invalid':
    'Pexels of Pixabay accepteert de sleutel niet. Controleer hem bij Instellingen, Video’s uit een opdracht.',
  'error.stock_limit':
    'Pexels of Pixabay geeft nu geen video’s meer. Probeer het over een uur opnieuw, of kies een andere bron.',
  'error.voice_real_person':
    'De app doet geen stem van een echt persoon na. Beschrijf liever hoe de stem klinkt: leeftijd, accent, tempo en sfeer.',
  'error.voice_description_unsuitable':
    'Deze stem maakt de app niet. Beschrijf een stem die voor iedereen geschikt is.',
  'error.voice_description_length':
    'Beschrijf de stem in één tot drie zinnen, van 20 tot 500 tekens.',
  'error.voice_places_full':
    'Je abonnement bij ElevenLabs heeft geen plek voor nog een stem. Verwijder er een die je niet gebruikt, of neem daar een groter abonnement. De stemmen die je hoorde, blijven hier 90 dagen staan.',
  'error.voice_no_key':
    'Voor deze stem heb je een eigen sleutel nodig. Vul hem in bij Instellingen, Video’s uit een opdracht.',
  'error.voice_key_invalid':
    'De dienst van deze stem accepteert de sleutel niet, of de sleutel mag geen tekst voorlezen. Controleer hem bij Instellingen.',
  'error.voice_limit':
    'Je tegoed of limiet bij de dienst van deze stem is op. Kies een andere stem, of probeer het later opnieuw.',
  'error.voice_not_in_plan':
    'Deze stem zit niet in je abonnement bij die dienst. Kies een andere stem, of daar een groter abonnement.',
  'error.voice_refused':
    'De dienst wilde deze tekst niet voorlezen. Verander de zin, of kies een andere stem.',
  'error.voice_offline':
    'De dienst van deze stem is niet bereikbaar. Controleer je internetverbinding en probeer het opnieuw.',
  'error.costs_money':
    'Deze stem kost geld. Ga eerst akkoord met de kosten.',
  'error.video_busy':
    'Deze video wordt gemaakt. Wacht tot hij klaar is.',
  'error.picture_failed':
    'Het beeld is niet gelukt. Probeer het opnieuw, of kies een andere bron.',
  'error.picture_missing':
    'Dit beeld is er niet meer. Kies een ander.',
  'error.picture_source_missing':
    'Deze bron van beeld kan nu niet worden gebruikt. Kijk bij Instellingen, Video’s uit een opdracht.',
  'error.unsupported_example':
    'Dit soort bestand werkt niet als voorbeeld. Kies een video, een plaatje of een tekst.',
  'error.unreadable_picture':
    'Dit plaatje kan niet worden gelezen. Kies een ander.',
  'error.picture_too_large':
    'Dit plaatje is te groot. Kies er een van hoogstens 40 MB en 50 miljoen beeldpunten.',
  'error.unreadable_text':
    'Deze tekst kan niet worden gelezen. Bewaar hem als gewone tekst en probeer het opnieuw.',
  'error.link_no_preview':
    'Deze pagina laat niets zien wat de app kan gebruiken. Maak een schermafbeelding en plak die hier.',
  'error.too_many_saved':
    'Er is geen plaats meer. Je kunt er hoogstens 200 bewaren.',
}

export default errors
