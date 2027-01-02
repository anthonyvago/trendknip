const create = {
  'create.nav': 'Maken',
  'create.title': 'Een video maken',
  'create.intro':
    'Kies eerst een stijl en beschrijf dan je video. Je eigen grafische kaart maakt de beelden.',

  'create.connect.title': 'Verbind eerst de computer met je grafische kaart',
  'create.connect.text':
    'De beelden worden gemaakt door ComfyUI, een gratis programma op die computer. Je kunt hier alvast de stijlen bekijken.',
  'create.connect.open': 'ComfyUI verbinden',

  'create.style': 'Kies een stijl',
  'create.style.drawn':
    'De voorbeelden van de vaste stijlen zijn tekeningen en foto’s die het idee laten zien. Jouw model maakt er iets eigens van, dus het resultaat kan anders zijn.',
  'create.style.animation': '2D-animatie',
  'create.style.animation.text': 'Getekende figuren met strakke lijnen en vrolijke kleuren.',
  'create.style.blocks': 'Blokkenwereld',
  'create.style.blocks.text': 'Vierkante figuren in een wereld van blokken, zoals in games.',
  'create.style.nineties': 'Jaren 90',
  'create.style.nineties.text': 'Levensechte homevideo op band, met ruis en warme kleuren.',
  'create.style.modern': 'Modern',
  'create.style.modern.text': 'Levensecht en scherp, met natuurlijk licht.',
  'create.style.example': 'Voorbeeld {number} van {name}',
  'create.style.own.make': 'Voorbeelden met mijn model',
  'create.style.own.again': 'Nieuwe voorbeelden',
  'create.style.own.back': 'Eerste voorbeelden terugzetten',
  'create.style.label': '{action}: {name}',
  'create.style.edit': 'Aanpassen',
  'create.style.delete': 'Verwijderen',
  'create.style.pending': 'De voorbeelden komen hier.',
  'create.style.none': 'Nog geen voorbeelden.',
  'create.style.failed':
    'De AI gaf geen bruikbaar antwoord. Daarom gebruikt deze stijl je eigen woorden.',
  'create.style.again': 'Opnieuw proberen',
  'create.style.cancel': 'Annuleren',

  'create.new': 'Je eigen stijl',
  'create.new.text':
    'Bedenk een stijl in een paar woorden. Je krijgt drie voorbeelden, gemaakt door je eigen model.',
  'create.new.open': 'Stijl maken met AI',
  'create.new.title': 'Je eigen stijl maken',
  'create.new.idea': 'Hoe moet het eruitzien?',
  'create.new.idea.example': 'Bijvoorbeeld: een prentenboek in waterverf, of poppetjes van klei',
  'create.new.ai': 'Laat {name} mijn idee uitwerken',
  'create.new.ai.help': 'Alleen wat je hierboven typt, gaat naar {name}.',
  'create.new.ai.none':
    'Zonder AI gebruikt de app je eigen woorden. In het Engels werkt dat het best. Kies bij de instellingen een AI, zoals Ollama, om je idee te laten uitwerken.',
  'create.new.ai.notice':
    'Je hebt een AI gekozen, maar nog niet bevestigd dat je teksten daarheen mogen. Kies hem opnieuw bij de instellingen. Tot dan gebruikt de app je eigen woorden.',
  'create.new.ai.settings': 'AI kiezen',
  'create.new.confirm': 'Stijl maken',

  'create.edit.title': 'Stijl aanpassen',
  'create.edit.name': 'Naam',
  'create.edit.look': 'Wat het model te lezen krijgt',
  'create.edit.look.help':
    'Beschrijf alleen hoe het eruitziet, liefst in het Engels. Maak daarna nieuwe voorbeelden om het verschil te zien.',
  'create.edit.save': 'Opslaan',
  'create.delete.title': 'Deze stijl verwijderen?',
  'create.delete.text': 'De stijl en de voorbeelden verdwijnen. Je video’s blijven.',

  'create.video': 'Beschrijf je video',
  'create.video.first': 'Kies hierboven eerst een stijl.',
  'create.video.style': 'Stijl: {name}',
  'create.video.prompt': 'Wat is er te zien?',
  'create.video.prompt.help':
    'Noem wie of wat er in beeld is, wat er gebeurt en waar. Engels werkt meestal het best. Laat geen echte, herkenbare mensen zien zonder hun toestemming.',
  'create.video.prompt.example':
    'Bijvoorbeeld: A baker takes a loaf out of the oven and smiles, early morning',
  'create.video.ratio': 'Vorm',
  'create.video.seconds': 'Lengte',
  'create.video.seconds.value': '{count} seconden',
  'create.video.quality': 'Kwaliteit',
  'create.video.quality.draft': 'Proef',
  'create.video.quality.full': 'Volledig',
  'create.video.quality.draft.help': 'Kleiner en sneller, om je beschrijving uit te proberen.',
  'create.video.quality.full.help':
    'Groter en scherper. Dit duurt langer en vraagt meer geheugen van de grafische kaart.',
  'create.video.silent':
    'De video heeft geen geluid. Je eigen stem en tekst voeg je daarna toe bij het bewerken.',
  'create.video.server': 'Je beschrijving gaat naar {server}, en nergens anders heen.',
  'create.video.start': 'Video maken',

  'create.list': 'Gemaakte video’s',
  'create.list.empty': 'Hier verschijnen de video’s die je laat maken.',
  'create.list.closing':
    'Je kunt de app gewoon sluiten. De andere computer werkt door, en de app haalt de video op zodra je hem weer opent.',
  'create.open': 'Bewerken',
  'create.open.label': '{title} bewerken',
  'create.cancel': 'Annuleren',
  'create.cancel.label': 'Stoppen met maken: {title}',
  'create.retry': 'Opnieuw proberen',
  'create.retry.label': 'Opnieuw proberen: {title}',
  'create.remove': 'Weghalen',
  'create.remove.label': 'Weghalen: {title}',
  'create.reuse': 'Beschrijving opnieuw gebruiken',
  'create.reuse.label': 'Beschrijving opnieuw gebruiken: {title}',

  'create.stage.queued': 'Wacht op zijn beurt',
  'create.stage.thinking': 'De AI werkt je idee uit',
  'create.stage.sending': 'Versturen naar ComfyUI',
  'create.stage.waiting': 'ComfyUI is nog met iets anders bezig',
  'create.stage.working': 'De grafische kaart is bezig',
  'create.stage.working.time': 'De grafische kaart is bezig, al {time}',
  'create.stage.silent': 'De andere computer geeft geen antwoord. De app blijft het proberen.',
  'create.stage.fetching': 'De video ophalen',
  'create.stage.fetching.pictures': 'De voorbeelden ophalen',
  'create.cancelled': 'Geannuleerd',
  'create.ready': 'Klaar',
  'create.finished': 'De video {title} is klaar.',
  'create.finished.failed': 'Het maken van {title} is gestopt.',

  'create.made': 'Gemaakt met AI',
  'create.publish.title': 'Deze video is met AI gemaakt',
  'create.publish.text':
    'Ziet hij er echt uit, dan vraagt YouTube je om dat bij het plaatsen te melden. Andere platforms hebben vaak een vergelijkbare regel. Postiz doet dit niet vanzelf.',
  'create.delete.copy':
    'Van deze video staat nergens anders een origineel, behalve misschien nog in ComfyUI. Clips die je hebt geëxporteerd, blijven staan.',

  'create.settings.intro':
    'TrendKnip laat video’s maken door ComfyUI, op een computer met een goede grafische kaart in je eigen netwerk.',
  'create.settings.address': 'Adres van ComfyUI',
  'create.settings.address.help':
    'Bijvoorbeeld 192.168.1.20. De app vult http:// en poort 8188 zelf aan. Alleen adressen in je eigen netwerk werken.',
  'create.settings.test': 'Verbinding testen',
  'create.settings.ok': 'Het werkt. ComfyUI {version} gebruikt {device}.',
  'create.settings.missing':
    'De verbinding werkt, maar ComfyUI mist nog deze bestanden. Download ze daar en test opnieuw:',
  'create.settings.how': 'Zo zet je ComfyUI klaar',
  'create.settings.how.1': 'Installeer ComfyUI op de computer met de grafische kaart.',
  'create.settings.how.2':
    'Open daar het sjabloon Wan 2.2 5B, download de bestanden die het vraagt, en maak één video als proef.',
  'create.settings.how.3':
    'Start ComfyUI daarna met --listen erachter. Anders is het alleen op die computer zelf te bereiken.',
  'create.settings.how.4': 'Vul hierboven het adres van die computer in.',
  'create.settings.download': 'ComfyUI downloaden',
  'create.settings.models': 'Uitleg over het model',
  'create.settings.safety':
    'ComfyUI vraagt geen wachtwoord. Iedereen in je netwerk kan het dan gebruiken. Laat in de firewall alleen de computer met TrendKnip toe, en zet de poort nooit open naar internet.',
}

export default create
