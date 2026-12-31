const settings = {
  // General
  "settings.nav": "Onderdelen van de instellingen",
  "settings.group.app": "App",
  "settings.group.videos": "Video’s vinden",
  "settings.group.making": "Clips maken",
  "settings.group.publishing": "Publiceren",
  "settings.section.appearance": "Uiterlijk",
  "settings.section.appearance.intro": "Kies de taal en de kleuren van de app.",
  "settings.section.storage": "Opslag",
  "settings.section.storage.intro":
    "Zie hoeveel ruimte TrendKnip gebruikt op je computer.",
  "settings.section.updates": "Updates",
  "settings.section.updates.intro": "Bepaal hoe de app zichzelf bijwerkt.",
  "settings.section.about": "Over",
  "settings.section.about.intro":
    "Versie, privacy, licenties en hulp bij problemen.",
  "settings.section.discover": "Trends",
  "settings.section.discover.intro":
    "Bepaal welke video’s je ziet onder Ontdekken.",
  "settings.section.imports": "Importeren",
  "settings.section.imports.intro":
    "Bepaal hoe video’s in de app komen en hoelang ze blijven staan.",
  "settings.section.ai": "Highlights kiezen",
  "settings.section.ai.intro":
    "Kies wie de beste momenten uit een video haalt. Je kunt dit altijd wijzigen.",
  "settings.section.create": "Video’s uit een opdracht",
  "settings.section.create.intro":
    "Dit geldt voor nieuwe video’s. Bij elke opdracht kun je het nog wijzigen.",
  "settings.section.transcription": "Transcriptie",
  "settings.section.transcription.intro":
    "De app zet spraak om in tekst op je eigen computer. Die tekst wordt gebruikt voor highlights en ondertitels.",
  "settings.section.clips": "Clips",
  "settings.section.clips.intro":
    "Deze keuzes gelden voor elke nieuwe analyse.",
  "settings.section.captions": "Ondertitels",
  "settings.section.captions.intro":
    "Kies de stijl voor nieuwe clips, of maak je eigen stijl. Per clip kun je die altijd nog veranderen.",
  "settings.section.logo": "Logo",
  "settings.section.logo.intro": "Zet je eigen logo in elke clip.",
  "settings.section.export": "Exporteren",
  "settings.section.export.intro": "Bepaal hoe je clips worden opgeslagen.",
  "settings.section.postiz": "Postiz",
  "settings.section.postiz.intro":
    "Met Postiz plaats of plan je clips op je kanalen, zoals TikTok en Instagram.",
  "settings.saved": "Opgeslagen",
  "settings.not_saved": "Niet opgeslagen.",
  "settings.cancel": "Annuleren",
  "settings.close": "Sluiten",
  "settings.retry": "Opnieuw proberen",
  "settings.advanced": "Geavanceerde opties",
  "settings.address": "Adres",
  "settings.problem.number":
    "Vul een heel getal in van {min} tot en met {max}.",
  "settings.problem.required": "Vul hier iets in.",
  "settings.problem.too_long": "Gebruik niet meer dan {max} tekens.",
  "settings.problem.address":
    "Dit is geen geldig adres. Een adres begint met https://.",
  "settings.problem.https":
    "Gebruik een adres dat begint met https://. Anders is je sleutel onderweg leesbaar voor anderen.",

  // Keys and connections
  "settings.secret.present": "Ingesteld en veilig bewaard",
  "settings.secret.placeholder": "Plak hier je sleutel",
  "settings.secret.help":
    "Je sleutel komt in de sleutelhanger van je computer en is daarna niet meer te zien.",
  "settings.secret.save": "Bewaren",
  "settings.secret.replace": "Vervangen",
  "settings.secret.remove": "Verwijderen",
  "settings.secret.remove_title": "Sleutel verwijderen?",
  "settings.secret.remove_text":
    "De app kan deze dienst dan niet meer gebruiken. Wil je later weer verder, dan heb je de sleutel opnieuw nodig.",
  "settings.secret.remove_confirm": "Sleutel verwijderen",
  "settings.secret.elsewhere":
    "Je opgeslagen sleutel hoort bij {stored}. De app stuurt hem niet naar {current}. Plak hieronder de sleutel voor {current}. Die vervangt de opgeslagen sleutel.",
  "settings.secret.remove_other": "Opgeslagen sleutel verwijderen",
  "settings.secret.address_first":
    "Vul eerst het adres van de server in. Daarna kun je de sleutel ervoor invullen.",
  "settings.test.running": "Testen…",

  // Appearance
  "settings.language": "Taal",
  "settings.language.label": "Taal van de app",
  "settings.language.system": "Taal van je computer",
  "settings.theme": "Thema",

  "settings.return": "Terug",
  "settings.return.project": "Terug naar het project",
  "settings.return.video": "Terug naar de video",

  // Trends
  "settings.youtube.key": "YouTube-sleutel",
  "settings.youtube.why":
    "Hiermee haalt de app je eigen lange video’s en ideeën van anderen op. Je maakt de sleutel gratis bij Google, de eigenaar van YouTube. Zonder sleutel kun je gewoon met eigen bestanden werken.",
  "settings.youtube.how": "Hoe kom ik aan een sleutel?",
  "settings.youtube.step1": "1. Maak een project",
  "settings.youtube.step1.text":
    'Log in met je Google-account. Google vraagt hierbij om verificatie in twee stappen. Geef het project een naam, bijvoorbeeld TrendKnip, en klik op "Create". Een betaalrekening is niet nodig.',
  "settings.youtube.step1.open": "Google Cloud openen",
  "settings.youtube.step2": "2. Zet de YouTube-gegevens aan",
  "settings.youtube.step2.text":
    'Controleer of bovenaan je nieuwe project staat en klik op "Enable". Doe dit eerst: anders kun je deze API bij stap 3 niet kiezen. Zie je "Manage" in plaats van "Enable"? Dan staat hij al aan.',
  "settings.youtube.step2.open": "YouTube Data API openen",
  "settings.youtube.step3": "3. Maak de sleutel",
  "settings.youtube.step3.text":
    'Klik bovenaan op "Create credentials" en daarna op "API key". Er opent een formulier. Google verandert dit soms een beetje, dus let op het volgende:',
  "settings.youtube.step3.name": "De naam mag je zo laten.",
  "settings.youtube.step3.api":
    'Google vraagt voor welke API de sleutel is ("API restrictions"). Dat is verplicht. Kies alleen "YouTube Data API v3". Staat die er niet bij? Doe dan stap 2 in hetzelfde project en laad de pagina opnieuw.',
  "settings.youtube.step3.application":
    'Laat "Application restrictions" op "None" staan. De andere keuzes zijn voor websites, servers en telefoons. Daarmee werkt de sleutel niet in TrendKnip.',
  "settings.youtube.step3.ignore":
    'Zie je een waarschuwing over het "OAuth consent screen" of uitleg over een "service account"? Die mag je negeren. TrendKnip heeft geen van beide nodig.',
  "settings.youtube.step3.create": 'Klik op "Create".',
  "settings.youtube.step3.open": "Pagina met sleutels openen",
  "settings.youtube.step4": "4. Plak de sleutel in TrendKnip",
  "settings.youtube.step4.text":
    'Kopieer de sleutel die Google laat zien en plak hem in het veld "YouTube-sleutel". Deel hem met niemand.',
  "settings.youtube.test": "Sleutel testen",
  "settings.youtube.test.ok": "De sleutel werkt.",
  "settings.youtube.test.key_missing":
    "Er is nog geen sleutel. Plak hem hierboven.",
  "settings.youtube.test.key_invalid":
    "YouTube herkent deze sleutel niet. Kopieer hem opnieuw en kies Vervangen.",
  "settings.youtube.test.api_not_enabled":
    "De sleutel klopt, maar de YouTube Data API staat nog uit. Volg stap 2 van de uitleg en wacht een paar minuten.",
  "settings.youtube.test.quota_exceeded":
    "De sleutel werkt, maar je hebt het maximum voor vandaag bereikt. Morgen kun je weer verder.",
  "settings.youtube.test.youtube_error":
    "Nog niet getest: YouTube geeft nu geen bruikbaar antwoord. Je sleutel kan gewoon goed zijn. Probeer het later opnieuw.",
  "settings.youtube.test.offline":
    "Nog niet getest: YouTube is niet bereikbaar. Controleer je internetverbinding en probeer het opnieuw.",
  "settings.discover.feed": "Welke video’s",
  "settings.discover.region": "Land",
  "settings.discover.region.help": "Je ziet wat daar populair is.",
  "settings.discover.hide": "Verbergen",
  "settings.discover.short": "Korte video’s",
  "settings.discover.short.help":
    "Uit korte video’s zijn meestal weinig clips te halen.",
  "settings.discover.short.none": "Niet verbergen",
  "settings.discover.short.minutes": "Korter dan {count} minuten verbergen",
  "settings.discover.short.minutes.one": "Korter dan 1 minuut verbergen",
  "settings.discover.live": "Livestreams verbergen",
  "settings.discover.live.help":
    "Een uitzending die nog loopt, kun je niet knippen.",
  "settings.background": "Als het venster dicht is",
  "settings.background.toggle": "Actief blijven in de achtergrond",
  "settings.background.help":
    "De app blijft dan bereikbaar via het pictogram in de menubalk of het systeemvak, en werkt je lijst bij. Via dat pictogram sluit je de app ook af.",
  "settings.youtube_data": "Gegevens van YouTube",
  "settings.youtube_data.intro":
    "De app vernieuwt of verwijdert gegevens van video’s binnen 30 dagen. Je kunt ze ook zelf wissen.",
  "settings.youtube_data.delete": "Alle YouTube-gegevens wissen",
  "settings.youtube_data.deleted": "De gegevens zijn gewist.",
  "settings.youtube_data.title": "Alle YouTube-gegevens wissen?",
  "settings.youtube_data.goes": "Dit verdwijnt",
  "settings.youtube_data.goes.videos": "Alle video’s in Ontdekken",
  "settings.youtube_data.goes.marks":
    "Welke video’s je hebt bewaard, verborgen of gezien",
  "settings.youtube_data.goes.channels":
    "De kanalen die je volgt of hebt verborgen",
  "settings.youtube_data.stays": "Dit blijft",
  "settings.youtube_data.stays.projects": "Je projecten, clips en bestanden",
  "settings.youtube_data.stays.topics": "Je onderwerpen en populaire lijsten",
  "settings.youtube_data.stays.settings": "Je YouTube-sleutel en instellingen",
  "settings.youtube_data.confirm": "Gegevens wissen",

  // Import
  "settings.imports.youtube": "Video’s van internet ophalen",
  "settings.imports.youtube.intro":
    "Hiermee haalt de app een video uit Ontdekken of van een link zelf op. Staat dit uit, dan kies je steeds een bestand op je computer.",
  "settings.imports.youtube.toggle": "Video’s ophalen met yt-dlp",
  "settings.imports.youtube.help":
    "Dit is niet goedgekeurd door YouTube en staat daarom standaard uit.",
  "settings.imports.consent.title": "Lees dit voordat je het aanzet",
  "settings.imports.consent.terms":
    "Volgens de voorwaarden van YouTube mag je video’s alleen downloaden als YouTube dat toestaat. Deze functie heeft die toestemming niet, ook niet voor video’s met een Creative Commons-licentie.",
  "settings.imports.consent.risk":
    "YouTube kan je sleutel blokkeren. Dan werkt Ontdekken niet meer.",
  "settings.imports.consent.rights":
    "Je geeft per video aan welk recht je hebt om hem te gebruiken. Daar ben je zelf verantwoordelijk voor.",
  "settings.imports.consent.refusal":
    "YouTube weigert regelmatig een download. De app omzeilt dat niet.",
  "settings.imports.consent.alternative":
    "Liever niet? Dan kies je zelf een videobestand. Al het andere werkt hetzelfde.",
  "settings.imports.consent.cancel": "Uit laten",
  "settings.imports.consent.accept": "Ik begrijp het, zet aan",
  "settings.imports.cleanup": "Opruimen",
  "settings.imports.cleanup.intro":
    "Lange video’s nemen veel ruimte in. Je geëxporteerde clips blijven altijd staan.",
  "settings.imports.cleanup.toggle": "Bronvideo’s automatisch verwijderen",
  "settings.imports.cleanup.days": "Aantal dagen",
  "settings.imports.cleanup.days.help":
    "Geteld vanaf de laatste keer dat je de video gebruikte. Zolang je er geen clip van hebt geëxporteerd, blijft de video staan.",

  // AI
  "settings.ai.method": "Manier om highlights te kiezen",
  "settings.ai.quick": "Zonder AI",
  "settings.ai.quick.help":
    "Gratis en meteen klaar. Kijkt naar spreektempo, vragen en stiltes. Er gaat niets naar buiten.",
  "settings.ai.anthropic": "Claude van Anthropic",
  "settings.ai.anthropic.help":
    "Begrijpt de inhoud goed. Je betaalt Anthropic per gebruik en stuurt de tekst van de video mee.",
  "settings.ai.openai": "OpenAI of een vergelijkbare dienst",
  "settings.ai.openai.help":
    "Begrijpt de inhoud goed. Je betaalt de dienst per gebruik en stuurt de tekst van de video mee.",
  "settings.ai.gemini": "Gemini van Google",
  "settings.ai.gemini.help":
    "Begrijpt de inhoud goed. Gebruik gaat via je Google-account. Je stuurt de tekst van de video mee.",
  "settings.ai.service.anthropic": "Anthropic",
  "settings.ai.service.openai": "OpenAI",
  "settings.ai.service.gemini": "Google",
  "settings.ai.notice.title": "De tekst van je video gaat naar buiten",
  "settings.ai.notice.text":
    "Bij elke analyse stuurt de app wat er in de video wordt gezegd, als tekst, naar {service}. Ook waar je kanaal over gaat en je wensen voor clips gaan mee, als je die hebt ingevuld. Beeld en geluid blijven op je computer.",
  "settings.ai.notice.people":
    "Zeggen mensen in de video iets persoonlijks of vertrouwelijks, vraag dan eerst of dit mag.",
  "settings.ai.notice.cost":
    "De dienst rekent kosten via je eigen account en heeft een eigen privacybeleid.",
  "settings.ai.notice.accept": "Begrepen, deze AI gebruiken",
  "settings.ai.key": "Sleutel van de dienst",
  "settings.ai.key.open": "Sleutel aanmaken op de website",
  "settings.ai.checking": "Verbinding controleren…",
  "settings.ai.retry": "Opnieuw controleren",
  "settings.ai.status.ok": "Verbonden",
  "settings.ai.status.bad_key":
    "De dienst accepteert deze sleutel niet. Kopieer hem opnieuw en kies Vervangen.",
  "settings.ai.status.unreachable":
    "De dienst is niet bereikbaar. Controleer je internetverbinding en het adres.",
  "settings.ai.status.no_models":
    "De dienst antwoordt, maar biedt geen modellen aan. Controleer je account of het adres.",
  "settings.ai.status.rate_limited":
    "De dienst is even te druk, of je tegoed is op. Controleer je account of probeer het later opnieuw.",
  "settings.ai.status.error":
    "De dienst gaf een onverwacht antwoord. Probeer het later opnieuw.",
  "settings.ai.model": "Model",
  "settings.ai.model.choose": "Kies een model",
  "settings.ai.model.help": "Deze lijst komt rechtstreeks van de aanbieder.",
  "settings.ai.address.openai": "Een andere dienst gebruiken",
  "settings.ai.address.openai.help":
    "Voor diensten die werken zoals OpenAI. Laat leeg voor OpenAI zelf.",
  "settings.ollama.get": "Ollama downloaden",
  "settings.ai.ollama": "Je eigen AI, thuis (Ollama)",
  "settings.ai.ollama.help":
    "Gratis. Ollama is een programma op deze computer of op een andere bij jou thuis. Je tekst gaat niet naar een bedrijf.",
  "settings.ollama.where": "Waar draait Ollama?",
  "settings.ollama.here": "Op deze computer",
  "settings.ollama.elsewhere": "Op een andere computer in mijn netwerk",
  "settings.ollama.address.help":
    "De naam of het nummer van die computer, zoals homeserver of 192.168.1.20. De app vult de rest aan.",
  "settings.ollama.place.here": "deze computer",
  "settings.ollama.connected": "Verbonden met Ollama op {place}",
  "settings.ollama.text.here":
    "De tekst van je video blijft op deze computer.",
  "settings.ollama.text.network":
    "De tekst van je video gaat naar {place} en blijft binnen je eigen netwerk.",
  "settings.ollama.text.away":
    "De tekst van je video gaat naar {place}, via internet.",
  "settings.ollama.no_models":
    "Ollama heeft nog geen model. Download er hieronder een.",
  "settings.ollama.http_only":
    "Ollama op {place} antwoordt, maar alleen zonder https. Dat is prima binnen je eigen netwerk.",
  "settings.ollama.use": "{address} gebruiken",
  "settings.ollama.not_ollama":
    "Op dit adres antwoordt iets, maar dat is niet Ollama. Controleer het getal na de dubbele punt. Meestal is dat 11434.",
  "settings.ollama.silent.here":
    "Ollama is niet gevonden op deze computer. Installeer het, start het en controleer daarna opnieuw.",
  "settings.ollama.silent": "Ollama op {place} antwoordt niet. Kijk dit na:",
  "settings.ollama.check.on": "Staat die computer aan?",
  "settings.ollama.check.runs": "Draait Ollama daar?",
  "settings.ollama.check.host":
    "Mogen andere computers erbij? Dan staat OLLAMA_HOST in Ollama op 0.0.0.0.",
  "settings.ollama.check.firewall":
    "Laat de firewall van die computer poort 11434 door?",
  "settings.ollama.manual": "Handleiding van Ollama openen",
  "settings.next.problem.not_ollama":
    "Op het adres van Ollama antwoordt een ander programma.",
  "settings.next.problem.http_only":
    "Ollama antwoordt alleen zonder https.",
  "settings.ollama.pull": "Nog een model downloaden",
  "settings.ollama.pull.help":
    "Zoek een model op de website van Ollama en neem de naam over. Kies er een dat kleiner is dan het geheugen van je computer. Modellen met cloud in de naam werken hier niet, omdat je tekst dan je computer verlaat.",
  "settings.ollama.pull.start": "Downloaden",
  "settings.ollama.browse": "Modellen bekijken",
  "settings.ollama.downloading": "{model} wordt gedownload",
  "settings.ollama.stay": "Blijf op dit scherm tot de download klaar is.",
  "settings.ollama.stop": "Download stoppen",
  "settings.ollama.failed":
    "{model} is niet gedownload. Controleer de naam en je internetverbinding.",
  "settings.ai.key.not_needed":
    "Deze dienst staat op je eigen computer, dus een sleutel is niet nodig.",

  // What the next analysis uses
  "settings.next.quick": "De volgende analyse kiest highlights zonder AI.",
  "settings.next.ai":
    "De volgende analyse gebruikt {service} met het model {model}.",
  "settings.next.blocked": "Zo lukt de volgende analyse niet.",
  "settings.next.without_ai": "Verder zonder AI",
  "settings.next.read": "Lees wat er naar buiten gaat",
  "settings.next.problem.notice": "Lees eerst wat er naar deze AI gaat.",
  "settings.next.problem.no_key": "Er ontbreekt nog een sleutel.",
  "settings.next.problem.bad_key": "De dienst accepteert je sleutel niet.",
  "settings.next.problem.no_model": "Kies nog een model.",
  "settings.next.problem.model_gone":
    "De aanbieder biedt het gekozen model niet meer aan. Kies een ander model.",
  "settings.next.problem.no_models": "Er is nog geen model om te gebruiken.",
  "settings.next.problem.unreachable": "De gekozen AI is niet bereikbaar.",
  "settings.next.problem.rate_limited":
    "De dienst is te druk, of je tegoed is op.",
  "settings.next.problem.error": "De dienst gaf een onverwacht antwoord.",
  "settings.next.speech":
    "De volgende analyse gebruikt het spraakmodel {name}.",
  "settings.next.speech_download":
    "Het staat nog niet op je computer. De app downloadt het dan eerst ({size}).",
  "settings.next.speech_gone":
    "Het gekozen spraakmodel bestaat niet meer. Kies een ander model.",

  // Transcription
  "settings.model.label": "Spraakmodel",
  "settings.model.intro":
    "Een groter model maakt minder fouten, maar is trager. Je downloadt het één keer.",
  "settings.model.recommended": "Aanbevolen",
  "settings.model.others": "Andere modellen",
  "settings.model.tiny": "Heel klein",
  "settings.model.tiny.help": "Heel snel, met veel fouten.",
  "settings.model.base": "Klein",
  "settings.model.base.help": "Snel, met af en toe fouten.",
  "settings.model.small": "Normaal",
  "settings.model.small.help": "Goede balans tussen snelheid en kwaliteit.",
  "settings.model.medium": "Groot",
  "settings.model.medium.help": "Nauwkeurig, maar traag zonder videokaart.",
  "settings.model.large-v3": "Heel groot",
  "settings.model.large-v3.help":
    "Het nauwkeurigst. Alleen handig met een sterke videokaart.",
  "settings.model.large-v3-turbo": "Heel groot, versneld",
  "settings.model.large-v3-turbo.help":
    "Bijna zo nauwkeurig als het grootste model, maar sneller.",
  "settings.model.face_landmarker": "Gezichten vinden",
  "settings.model.size": "{size} om te downloaden.",
  "settings.model.installed": "Staat op je computer ({size}).",
  "settings.model.download": "Downloaden",
  "settings.model.download.label": "{name} downloaden",
  "settings.model.downloading": "{name} wordt gedownload",
  "settings.model.stop": "Stoppen",
  "settings.model.stop.label": "Download van {name} stoppen",
  "settings.model.background": "Je kunt intussen gewoon verder.",
  "settings.model.failed":
    "Downloaden is niet gelukt. Controleer je internetverbinding en probeer het opnieuw.",
  "settings.model.delete": "Verwijderen",
  "settings.model.delete.label": "{name} verwijderen",
  "settings.model.delete.title": "{name} verwijderen?",
  "settings.model.delete.text":
    "Dit maakt {size} vrij. Je kunt het model later opnieuw downloaden.",
  "settings.model.delete.confirm": "Model verwijderen",
  "settings.model.face": "Gezichten in beeld houden",
  "settings.model.face.intro":
    "Een klein model zoekt waar gezichten zijn, zodat mensen in beeld blijven. Het herkent niet wie iemand is.",
  "settings.speech.language": "Taal van je video’s",
  "settings.speech.language.label": "Gesproken taal",
  "settings.speech.language.help":
    "Kies een vaste taal als de app zich vaak vergist.",
  "settings.speech.language.auto": "Automatisch herkennen",
  "settings.speech.speed": "Snelheid",
  "settings.speech.gpu": "Videokaart gebruiken",
  "settings.speech.gpu.help": "Veel sneller. Gevonden: {name}.",
  "settings.speech.chip": "Grafische chip gebruiken (experimenteel)",
  "settings.speech.chip.help":
    "Kan op sommige Macs sneller zijn. De app probeert het eerst uit en gebruikt de chip alleen als die sneller is en dezelfde woorden hoort.",
  "settings.speech.chip.untried":
    "De app probeert dit bij je volgende video van meer dan 5 minuten.",
  "settings.speech.chip.chip":
    "Met dit spraakmodel is de chip van deze Mac {gain} keer zo snel. De app gebruikt hem vanaf nu.",
  "settings.speech.chip.slower":
    "Met dit spraakmodel is de chip op deze Mac niet duidelijk sneller, dus blijft de app de processor gebruiken.",
  "settings.speech.chip.different":
    "Met dit spraakmodel hoorde de chip andere woorden dan de processor, dus blijft de app de processor gebruiken.",
  "settings.speech.chip.failed":
    "De chip werkt niet goed met dit spraakmodel, dus blijft de app de processor gebruiken.",
  "settings.speech.cpu":
    "De processor van je computer doet het werk. Alleen met een geschikte videokaart van NVIDIA kan het sneller.",
  "settings.speech.checking": "Je computer wordt bekeken…",

  // Clips
  "settings.clips.length": "Lengte",
  "settings.clips.length.intro": "De app zoekt momenten die hiertussen vallen.",
  "settings.clips.shortest": "Kortste clip",
  "settings.clips.longest": "Langste clip",
  "settings.clips.seconds": "In seconden",
  "settings.clips.count": "Aantal",
  "settings.clips.count.label": "Clips per video",
  "settings.clips.count.help":
    "Dit is het maximum. Een korte video levert minder op.",
  "settings.clips.wishes": "Jouw wensen",
  "settings.clips.topic": "Waar gaat je kanaal over?",
  "settings.clips.topic.help":
    "Een paar woorden, niet verplicht. Een AI let hierop bij het kiezen van momenten. Kies je een AI-dienst, dan gaat deze tekst mee.",
  "settings.clips.topic.example": "Bijvoorbeeld: tuinieren voor beginners",
  "settings.clips.wishes.label": "Waar moet de AI op letten?",
  "settings.clips.wishes.help": "Dit werkt alleen als je een AI hebt gekozen.",
  "settings.clips.wishes.example": "Zoek vooral grappige momenten",

  // Export
  "settings.export.ratio": "Formaat",
  "settings.export.ratio.intro":
    "Dit is het begin voor nieuwe clips. Per clip kun je het aanpassen.",
  "settings.export.ratio.vertical": "Staand",
  "settings.export.ratio.vertical.help": "9:16, voor TikTok, Reels en Shorts",
  "settings.export.ratio.square": "Vierkant",
  "settings.export.ratio.square.help": "1:1, voor een tijdlijn",
  "settings.export.ratio.wide": "Liggend",
  "settings.export.ratio.wide.help": "16:9, voor YouTube",
  "settings.export.pauses": "Pauzes",
  "settings.export.pauses.intro":
    "Haal stiltes uit nieuwe clips, zodat ze vlotter klinken. Per clip kun je dit altijd aanpassen.",
  "settings.export.pauses.keep": "Laten staan",
  "settings.export.pauses.keep.help": "De clip klinkt zoals de video.",
  "settings.export.pauses.long": "Lange pauzes weg",
  "settings.export.pauses.long.help":
    "Stiltes van een seconde of langer. Een korte adempauze blijft.",
  "settings.export.pauses.all": "Alle pauzes weg",
  "settings.export.pauses.all.help":
    "Ook stiltes vanaf een halve seconde. Klinkt vlot, soms gehaast.",
  "settings.export.folder": "Map voor je clips",
  "settings.export.folder.choose": "Andere map kiezen",
  "settings.export.folder.reset": "Standaardmap gebruiken",
  "settings.export.pattern": "Bestandsnaam",
  "settings.export.pattern.label": "Opbouw van de naam",
  "settings.export.pattern.example": "Voorbeeld: {name}",
  "settings.export.pattern.add": "Toevoegen:",
  "settings.export.pattern.title": "Titel",
  "settings.export.pattern.rank": "Nummer",
  "settings.export.pattern.ratio": "Formaat",
  "settings.export.pattern.date": "Datum",
  "settings.export.pattern.project": "Project",
  "settings.export.pattern.sample_title": "het-geheim-van-goed-brood",
  "settings.export.pattern.sample_project": "bakken-met-sam",
  "settings.export.pattern.unknown":
    "Er staat een onbekend deel tussen accolades. Gebruik de knoppen hieronder.",
  "settings.export.pattern.characters":
    'Deze tekens kunnen niet in een bestandsnaam: \\ / : * ? " < > |',
  "settings.export.extra": "Extra",
  "settings.export.srt": "Ondertitels ook los bewaren",
  "settings.export.srt.help":
    "Zet een .srt-bestand naast elke clip. Handig voor YouTube of een ander bewerkprogramma.",
  "settings.export.loudness": "Geluidsniveau",
  "settings.export.loudness.help":
    "Zo klinken al je clips even hard. Een lager getal is zachter.",
  "settings.export.loudness.default": "{level} LUFS (aanbevolen)",
  "settings.export.loudness.level": "{level} LUFS",
  "settings.export.hardware": "Sneller exporteren met de videokaart",
  "settings.export.hardware.help":
    "De app test eerst of dit werkt en gebruikt anders de processor.",

  // Postiz
  "settings.postiz.where": "Waar draait je Postiz?",
  "settings.postiz.intro": "Postiz is een aparte dienst met een eigen account.",
  "settings.postiz.cloud": "Postiz Cloud",
  "settings.postiz.cloud.help":
    "Het makkelijkst om mee te beginnen. Bekijk vooraf de prijs op de website van Postiz.",
  "settings.postiz.own": "Eigen server",
  "settings.postiz.own.help":
    "Alleen als jij of iemand anders Postiz zelf heeft geïnstalleerd.",
  "settings.postiz.address.help":
    "Meestal het adres van je Postiz met /api erachter.",
  "settings.postiz.tiktok": "Let op bij een eigen server",
  "settings.postiz.tiktok.text":
    "Voor TikTok heb je een eigen TikTok-app nodig. Zolang TikTok die niet heeft gecontroleerd, zijn je berichten alleen voor jezelf zichtbaar. Er kunnen dan hooguit 5 mensen per 24 uur plaatsen, en hun account moet op privé staan.",
  "settings.postiz.youtube.text":
    "Voor YouTube heb je een eigen project bij Google nodig. Met Postiz Cloud is dit allemaal niet nodig.",
  "settings.postiz.connect": "Verbinden",
  "settings.postiz.key": "Sleutel van Postiz",
  "settings.postiz.key.help":
    "Je vindt hem in Postiz onder Settings, Developers, Public API.",
  "settings.postiz.open": "Postiz openen",
  "settings.postiz.test": "Verbinding testen",
  "settings.postiz.test.ok": "De verbinding werkt.",
  "settings.postiz.test.key_missing":
    "Er is nog geen sleutel. Plak hem hierboven.",
  "settings.postiz.test.key_invalid":
    "Postiz accepteert deze sleutel niet. Kopieer hem opnieuw en kies Vervangen.",
  "settings.postiz.test.unreachable":
    "Postiz is niet bereikbaar. Controleer je internetverbinding en het adres.",
  "settings.postiz.test.bad_address":
    "Op dit adres antwoordt geen Postiz. Controleer of er /api achter moet.",

  // Storage
  "settings.storage.loading": "Ruimte berekenen…",
  "settings.storage.used": "TrendKnip gebruikt {size}",
  "settings.storage.free": "Er is nog {size} vrij op je computer.",
  "settings.storage.media": "Bronvideo’s",
  "settings.storage.media.help": "Kopieën van de video’s waaruit je knipt",
  "settings.storage.work": "Tussenbestanden",
  "settings.storage.work.help":
    "Transcripties en andere resultaten van analyses",
  "settings.storage.exports": "Clips",
  "settings.storage.exports.help": "Geëxporteerde clips in de standaardmap",
  "settings.storage.models": "Modellen",
  "settings.storage.models.help": "Voor spraak en gezichten",
  "settings.storage.folder": "Map op je computer",
  "settings.storage.folder.intro":
    "Hier staan je projecten en modellen. Verwijder hier zelf geen bestanden, want dan raakt de app ze kwijt.",
  "settings.storage.open": "Map tonen",

  // About
  "settings.about.version": "TrendKnip {version}",
  "settings.about.ok": "In orde",
  "settings.about.missing": "Mist",
  "settings.about.checking": "Onderdelen controleren…",
  "settings.about.failed": "De controle is mislukt. Start de app opnieuw.",
  "settings.about.engine": "Verwerking",
  "settings.about.video": "Video",
  "settings.about.captions": "Ondertitels",
  "settings.about.analysis": "Spraak en gezichten",
  "settings.about.cpu": "Processor",
  "settings.about.report": "Hulp bij een probleem",
  "settings.about.privacy": "Privacy en voorwaarden",
  "settings.about.licences": "Licenties",
  "settings.about.licences.intro":
    "TrendKnip is gebouwd met software van anderen.",
  "settings.about.licences.show": "Licenties bekijken",

  // Privacy summary, also shown at the first start
  "settings.privacy.local": "Je video’s blijven op je computer",
  "settings.privacy.local.text":
    "Er is geen account en de app houdt niet bij wat je doet. Een clip gaat pas naar buiten als jij hem via Postiz publiceert.",
  "settings.privacy.youtube": "Ontdekken gebruikt YouTube",
  "settings.privacy.youtube.text":
    "De app vraagt met jouw sleutel gegevens over video’s op via de YouTube API Services. Google ziet daardoor welke landen en onderwerpen je opvraagt. Door TrendKnip te gebruiken ga je ook akkoord met de servicevoorwaarden van YouTube. Hoe Google met je gegevens omgaat, staat in het privacybeleid van Google.",
  "settings.privacy.ai": "Een AI-dienst krijgt alleen tekst",
  "settings.privacy.ai.text":
    "Kies je een AI-dienst, dan gaat de tekst van wat er wordt gezegd naar die dienst, met wat je invulde over je kanaal en je wensen. De app vertelt je dat vooraf. Je kunt ook zonder zo’n dienst werken.",
  "settings.privacy.people": "Mensen in beeld hebben ook rechten",
  "settings.privacy.people.text":
    "De app zoekt waar gezichten zijn en zet spraak om in tekst. Dat gebeurt allebei op je eigen computer, en de app herkent niet wie iemand is. Zijn mensen herkenbaar, dan kan hun toestemming toch nodig zijn, vooral in de EU en in de Amerikaanse staat Illinois. Vraag die vooraf.",
  "settings.privacy.rights": "Jij kiest wat je gebruikt",
  "settings.privacy.rights.text":
    "Gebruik alleen video’s van jezelf of video’s waarvoor je toestemming of een passende licentie hebt. Daar ben je zelf verantwoordelijk voor.",
  "settings.privacy.full": "Volledig privacybeleid lezen",
  "settings.privacy.youtube_terms": "Voorwaarden van YouTube",
  "settings.privacy.google_privacy": "Privacybeleid van Google",
};

export default settings;
