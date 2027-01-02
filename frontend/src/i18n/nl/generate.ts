const generate = {
  'generate.tabs': 'Manieren om te maken',
  'generate.tab.prompt': 'Uit een opdracht',
  'generate.tab.card': 'Met je grafische kaart',
  'generate.title': 'Beelden van je eigen grafische kaart',
  'generate.intro':
    'Kies eerst een stijl en beschrijf dan je video. Je eigen grafische kaart maakt de beelden.',

  'generate.connect.title': 'Verbind eerst de computer met je grafische kaart',
  'generate.connect.text':
    'De beelden worden gemaakt door ComfyUI, een gratis programma op die computer. Je kunt hier alvast de stijlen bekijken.',
  'generate.connect.open': 'ComfyUI verbinden',

  'generate.style': 'Kies een stijl',
  'generate.style.drawn':
    'De voorbeelden van de vaste stijlen zijn tekeningen en foto’s die het idee laten zien. Jouw model maakt er iets eigens van, dus het resultaat kan anders zijn.',
  'generate.style.animation': '2D-animatie',
  'generate.style.animation.text': 'Getekende figuren met strakke lijnen en vrolijke kleuren.',
  'generate.style.blocks': 'Blokkenwereld',
  'generate.style.blocks.text': 'Vierkante figuren in een wereld van blokken, zoals in games.',
  'generate.style.nineties': 'Jaren 90',
  'generate.style.nineties.text': 'Romantische modestijl op korrelige film, in warm licht.',
  'generate.style.modern': 'Modern',
  'generate.style.modern.text': 'Levensecht en scherp, met natuurlijk licht.',
  'generate.style.example': 'Voorbeeld {number} van {name}',
  'generate.style.own.make': 'Voorbeelden met mijn model',
  'generate.style.own.again': 'Nieuwe voorbeelden',
  'generate.style.own.back': 'Eerste voorbeelden terugzetten',
  'generate.style.label': '{action}: {name}',
  'generate.style.edit': 'Aanpassen',
  'generate.style.delete': 'Verwijderen',
  'generate.style.pending': 'De voorbeelden komen hier.',
  'generate.style.none': 'Nog geen voorbeelden.',
  'generate.style.failed':
    'De AI gaf geen bruikbaar antwoord. Daarom gebruikt deze stijl je eigen woorden.',
  'generate.style.again': 'Opnieuw proberen',
  'generate.style.cancel': 'Annuleren',

  'generate.new': 'Je eigen stijl',
  'generate.new.text':
    'Bedenk een stijl in een paar woorden. Je krijgt drie voorbeelden, gemaakt door je eigen model.',
  'generate.new.open': 'Stijl maken met AI',
  'generate.new.title': 'Je eigen stijl maken',
  'generate.new.idea': 'Hoe moet het eruitzien?',
  'generate.new.idea.example': 'Bijvoorbeeld: een prentenboek in waterverf, of poppetjes van klei',
  'generate.new.ai': 'Laat {name} mijn idee uitwerken',
  'generate.new.ai.help': 'Alleen wat je hierboven typt, gaat naar {name}.',
  'generate.new.ai.none':
    'Zonder AI gebruikt de app je eigen woorden. In het Engels werkt dat het best. Kies bij de instellingen een AI, zoals Ollama, om je idee te laten uitwerken.',
  'generate.new.ai.notice':
    'Je hebt een AI gekozen, maar nog niet bevestigd dat je teksten daarheen mogen. Kies hem opnieuw bij de instellingen. Tot dan gebruikt de app je eigen woorden.',
  'generate.new.ai.settings': 'AI kiezen',
  'generate.new.confirm': 'Stijl maken',

  'generate.edit.title': 'Stijl aanpassen',
  'generate.edit.name': 'Naam',
  'generate.edit.look': 'Wat het model te lezen krijgt',
  'generate.edit.look.help':
    'Beschrijf alleen hoe het eruitziet, liefst in het Engels. Maak daarna nieuwe voorbeelden om het verschil te zien.',
  'generate.edit.save': 'Opslaan',
  'generate.delete.title': 'Deze stijl verwijderen?',
  'generate.delete.text': 'De stijl en de voorbeelden verdwijnen. Je video’s blijven.',

  'generate.video': 'Beschrijf je video',
  'generate.video.first': 'Kies hierboven eerst een stijl.',
  'generate.video.style': 'Stijl: {name}',
  'generate.video.prompt': 'Wat is er te zien?',
  'generate.video.prompt.help':
    'Noem wie of wat er in beeld is, wat er gebeurt en waar. Engels werkt meestal het best. Laat geen echte, herkenbare mensen zien zonder hun toestemming.',
  'generate.video.prompt.example':
    'Bijvoorbeeld: A baker takes a loaf out of the oven and smiles, early morning',
  'generate.video.ratio': 'Vorm',
  'generate.video.seconds': 'Lengte',
  'generate.video.seconds.value': '{count} seconden',
  'generate.video.quality': 'Kwaliteit',
  'generate.video.quality.draft': 'Proef',
  'generate.video.quality.full': 'Volledig',
  'generate.video.quality.draft.help': 'Kleiner en sneller, om je beschrijving uit te proberen.',
  'generate.video.quality.full.help':
    'Groter en scherper. Dit duurt langer en vraagt meer geheugen van de grafische kaart.',
  'generate.video.silent':
    'De video heeft geen geluid. Je eigen stem en tekst voeg je daarna toe bij het bewerken.',
  'generate.video.server': 'Je beschrijving gaat naar {server}, en nergens anders heen.',
  'generate.video.start': 'Video maken',

  'generate.list': 'Gemaakte video’s',
  'generate.list.empty': 'Hier verschijnen de video’s die je laat maken.',
  'generate.list.closing':
    'Je kunt de app gewoon sluiten. De andere computer werkt door, en de app haalt de video op zodra je hem weer opent.',
  'generate.open': 'Bewerken',
  'generate.open.label': '{title} bewerken',
  'generate.cancel': 'Annuleren',
  'generate.cancel.label': 'Stoppen met maken: {title}',
  'generate.retry': 'Opnieuw proberen',
  'generate.retry.label': 'Opnieuw proberen: {title}',
  'generate.remove': 'Weghalen',
  'generate.remove.label': 'Weghalen: {title}',
  'generate.reuse': 'Beschrijving opnieuw gebruiken',
  'generate.reuse.label': 'Beschrijving opnieuw gebruiken: {title}',

  'generate.stage.queued': 'Wacht op zijn beurt',
  'generate.stage.thinking': 'De AI werkt je idee uit',
  'generate.stage.sending': 'Versturen naar ComfyUI',
  'generate.stage.waiting': 'ComfyUI is nog met iets anders bezig',
  'generate.stage.working': 'De grafische kaart is bezig',
  'generate.stage.working.time': 'De grafische kaart is bezig, al {time}',
  'generate.stage.silent': 'De andere computer geeft geen antwoord. De app blijft het proberen.',
  'generate.stage.fetching': 'De video ophalen',
  'generate.stage.fetching.pictures': 'De voorbeelden ophalen',
  'generate.cancelled': 'Geannuleerd',
  'generate.ready': 'Klaar',
  'generate.finished': 'De video {title} is klaar.',
  'generate.finished.failed': 'Het maken van {title} is gestopt.',

  'generate.made': 'Gemaakt met AI',
  'generate.publish.title': 'Deze video is met AI gemaakt',
  'generate.publish.text':
    'Ziet hij er echt uit, dan vraagt YouTube je om dat bij het plaatsen te melden. Andere platforms hebben vaak een vergelijkbare regel. Postiz doet dit niet vanzelf.',
  'generate.delete.copy':
    'Van deze video staat nergens anders een origineel, behalve misschien nog in ComfyUI. Clips die je hebt geëxporteerd, blijven staan.',

  'generate.settings.intro':
    'TrendKnip laat video’s maken door ComfyUI, op een computer met een goede grafische kaart in je eigen netwerk.',
  'generate.settings.address': 'Adres van ComfyUI',
  'generate.settings.address.help':
    'Bijvoorbeeld 192.168.1.20. De app vult http:// en poort 8188 zelf aan. Alleen adressen in je eigen netwerk werken.',
  'generate.settings.test': 'Verbinding testen',
  'generate.settings.ok': 'Het werkt. ComfyUI {version} gebruikt {device}.',
  'generate.settings.missing':
    'De verbinding werkt, maar ComfyUI mist nog deze bestanden. Download ze daar en test opnieuw:',
  'generate.settings.how': 'Zo zet je ComfyUI klaar',
  'generate.settings.how.1': 'Installeer ComfyUI op de computer met de grafische kaart.',
  'generate.settings.how.2':
    'Open daar het sjabloon Wan 2.2 5B, download de bestanden die het vraagt, en maak één video als proef.',
  'generate.settings.how.3':
    'Start ComfyUI daarna met --listen erachter. Anders is het alleen op die computer zelf te bereiken.',
  'generate.settings.how.4': 'Vul hierboven het adres van die computer in.',
  'generate.settings.download': 'ComfyUI downloaden',
  'generate.settings.models': 'Uitleg over het model',
  'generate.settings.safety':
    'ComfyUI vraagt geen wachtwoord. Iedereen in je netwerk kan het dan gebruiken. Laat in de firewall alleen de computer met TrendKnip toe, en zet de poort nooit open naar internet.',
}

export default generate
