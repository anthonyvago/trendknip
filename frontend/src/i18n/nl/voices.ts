const voices = {
  'voices': 'Stemmen',
  'voices.choose': 'Kies een stem',
  'voices.count': 'Stemmen om uit te kiezen',
  'voices.section': 'Vertelstem',
  'voices.system': 'een stem van je computer',
  'voices.own': 'Je eigen stem',
  'voices.now': 'Nu te horen: {name}',
  'voices.now.own': 'Nu te horen: je eigen stem',
  'voices.change': 'Andere stem',
  'voices.change_name': 'Andere stem voor {name}',
  'voices.use': 'Deze stem gebruiken',
  'voices.undo': 'Wissel met de vorige stem',
  'voices.all': 'Voor alle {count} video’s van deze opdracht',
  'voices.working': 'De nieuwe stem wordt ingesproken. Je kunt intussen verder werken.',
  'voices.search': 'Zoek een stem',
  'voices.gender': 'Man of vrouw',
  'voices.gender.f': 'vrouw',
  'voices.gender.m': 'man',
  'voices.style': 'Stijl',
  'voices.source': 'Bron',
  'voices.source.system': 'Windows of macOS',
  'voices.source.elevenlabs': 'ElevenLabs',
  'voices.source.gemini': 'Google',
  'voices.free': 'gratis',
  'voices.paid': 'betaald',
  'voices.paid.help': 'De app vraagt eerst of de kosten goed zijn.',
  'voices.listen_cost': '{name} laten horen, kost ongeveer {cost}',
  'voices.own_sentence': 'Mijn eerste zin',
  'voices.own_sentence_name': '{name} mijn eerste zin laten zeggen',
  'voices.stop': 'Stoppen',
  'voices.favourite': '{name} is een favoriet',
  'voices.nothing': 'Geen stem gevonden. Zoek iets anders, of haal een filter weg.',
  'voices.shown': '{count} van {total} stemmen',
  'voices.none':
    'Er zijn nog geen stemmen voor deze taal. Koppel ElevenLabs of Google voor stemmen die menselijk klinken, of spreek zelf in.',
  'voices.only_system':
    'Dit zijn de stemmen van je computer. Voor stemmen die menselijk klinken, koppel je ElevenLabs of Google.',
  'voices.more': 'Meer stemmen koppelen',
  'voices.connected': 'gekoppeld',
  'voices.open': '{name} openen',
  'voices.key': 'Sleutel van {name}',
  'voices.step3': 'Kopieer de sleutel en plak hem hieronder. Deel hem met niemand.',
  'voices.elevenlabs.short': 'veel stemmen, heel natuurlijk',
  'voices.elevenlabs.step1': 'Maak een account bij ElevenLabs en log in.',
  'voices.elevenlabs.step2':
    'Open de pagina met API-sleutels (“API Keys”) en maak een sleutel. Kun je rechten kiezen, geef dan toegang tot Text to Speech, Voice Generation, en lezen en schrijven van Voices.',
  'voices.elevenlabs.cost':
    'Een video van 35 seconden kost ongeveer 2 tot 4 dollarcent. Gratis krijg je elke maand een klein tegoed. Een licentie voor video’s die geld opleveren, zit bij het abonnement Starter, dat 6 dollar per maand kost. Prijzen van 31 december 2026.',
  'voices.elevenlabs.free_plan':
    'Je hebt het gratis abonnement van ElevenLabs. Dat is niet voor video’s die geld opleveren.',
  'voices.gemini.short': '30 stemmen, gratis te proberen',
  'voices.gemini.step1': 'Log in bij Google AI Studio met je Google-account.',
  'voices.gemini.step2': 'Klik op “Create API key” en kies of maak een project.',
  'voices.gemini.cost':
    'Google heeft een gratis deel, met een limiet. Google gebruikt je tekst dan om zijn producten te verbeteren. Betaal je, dan kost een video van 35 seconden ongeveer 2 dollarcent. Prijzen van 31 december 2026.',
  'voices.describe':
    'Beschrijf de stem die je wilt',
  'voices.describe.label':
    'Hoe klinkt de stem?',
  'voices.describe.help':
    'Bijvoorbeeld: een vrolijke jonge Vlaamse vrouw, een beetje brutaal, praat snel.',
  'voices.describe.needs_key':
    'Om deze stem te maken heeft de app een sleutel van ElevenLabs of Google nodig. Dat regel je in een paar minuten.',
  'voices.describe.make':
    'Maak er {count} om uit te kiezen, ongeveer {cost}',
  'voices.describe.again':
    'Maak er {count} andere, ongeveer {cost}',
  'voices.describe.goes':
    'Je beschrijving en een paar zinnen van het verhaal gaan naar {name}.',
  'voices.describe.goes.own_text':
    'Je beschrijving gaat naar {name}. Je hoort een tekst van hen.',
  'voices.describe.no_price':
    '{name} noemt hier geen prijs voor, dus dit is een schatting.',
  'voices.describe.full':
    'Alle {total} plekken voor je eigen stemmen bij ElevenLabs zijn bezet. Verwijder er hieronder of bij ElevenLabs een, of neem daar een groter abonnement.',
  'voices.describe.previews':
    'Nieuwe stemmen',
  'voices.describe.number':
    'Stem {number}',
  'voices.describe.name':
    'Een naam voor deze stem',
  'voices.describe.my_voice':
    'Mijn stem',
  'voices.made':
    'Stemmen die je maakte ({count})',
  'voices.made.one':
    'zelf gemaakt',
  'voices.made.name':
    'Naam van {name}',
  'voices.made.delete':
    'Verwijderen',
  'voices.made.delete_name':
    '{name} verwijderen',
  'voices.made.delete_sure':
    'De stem verdwijnt ook bij de dienst, en komt niet terug. Video’s die klaar zijn, blijven zoals ze zijn.',
  'voices.cost': 'De stem kost ongeveer {amount}.',
  'voices.cost.item': '{count} tekens van je verhaal gaan naar {name}: {amount}',
  'voices.cost.no': 'Nee, zonder deze stem',
  'voices.age.young': 'jong',
  'voices.age.middle': 'volwassen',
  'voices.age.old': 'ouder',
  'voices.style.warm': 'warm',
  'voices.style.calm': 'rustig',
  'voices.style.lively': 'levendig',
  'voices.style.friendly': 'vriendelijk',
  'voices.style.deep': 'diep',
  'voices.style.clear': 'helder',
  'voices.style.serious': 'serieus',
  'voices.style.excited': 'enthousiast',
  'voices.style.soft': 'zacht',
  'voices.style.confident': 'zelfverzekerd',
  'voices.style.casual': 'losjes',
  'voices.style.mysterious': 'geheimzinnig',
  'voices.style.energetic': 'energiek',
  'voices.style.firm': 'stevig',
  'voices.style.upbeat': 'opgewekt',
  'voices.accent.american': 'Amerikaans',
  'voices.accent.british': 'Brits',
  'voices.accent.australian': 'Australisch',
  'voices.accent.irish': 'Iers',
  'voices.accent.dutch': 'Nederlands',
  'voices.accent.flemish': 'Vlaams',
}

export default voices
