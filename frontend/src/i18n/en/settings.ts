import type nl from "../nl/settings";

const settings: Record<keyof typeof nl, string> = {
  // General
  "settings.nav": "Settings sections",
  "settings.group.app": "App",
  "settings.group.videos": "Finding videos",
  "settings.group.making": "Making clips",
  "settings.group.publishing": "Publishing",
  "settings.section.appearance": "Appearance",
  "settings.section.appearance.intro":
    "Choose the language and the colours of the app.",
  "settings.section.storage": "Storage",
  "settings.section.storage.intro":
    "See how much space TrendKnip uses on your computer.",
  "settings.section.updates": "Updates",
  "settings.section.updates.intro":
    "Decide how the app keeps itself up to date.",
  "settings.section.about": "About",
  "settings.section.about.intro":
    "Version, privacy, licences, and help with problems.",
  "settings.section.discover": "Trends",
  "settings.section.discover.intro":
    "Decide which videos you see under Discover.",
  "settings.section.imports": "Importing",
  "settings.section.imports.intro":
    "Decide how videos get into the app and how long they stay.",
  "settings.section.ai": "Choosing highlights",
  "settings.section.ai.intro":
    "Choose who picks the best moments from a video. You can always change this.",
  "settings.section.create": "Videos from a prompt",
  "settings.section.create.intro":
    "This is for new videos. You can still change it with every prompt.",
  "settings.section.transcription": "Transcription",
  "settings.section.transcription.intro":
    "The app turns speech into text on your own computer. That text is used for highlights and captions.",
  "settings.section.clips": "Clips",
  "settings.section.clips.intro": "These choices apply to every new analysis.",
  "settings.section.captions": "Captions",
  "settings.section.captions.intro":
    "Choose the style for new clips, or make your own. You can still change it for each clip.",
  "settings.section.logo": "Logo",
  "settings.section.logo.intro": "Put your own logo in every clip.",
  "settings.section.export": "Exporting",
  "settings.section.export.intro": "Decide how your clips are saved.",
  "settings.section.postiz": "Postiz",
  "settings.section.postiz.intro":
    "With Postiz you post or schedule clips on your channels, such as TikTok and Instagram.",
  "settings.saved": "Saved",
  "settings.not_saved": "Not saved.",
  "settings.cancel": "Cancel",
  "settings.close": "Close",
  "settings.retry": "Try again",
  "settings.advanced": "Advanced options",
  "settings.address": "Address",
  "settings.problem.number": "Enter a whole number from {min} to {max}.",
  "settings.problem.required": "Fill in something here.",
  "settings.problem.too_long": "Use no more than {max} characters.",
  "settings.problem.address":
    "This is not a valid address. An address starts with https://.",
  "settings.problem.https":
    "Use an address that starts with https://. Otherwise others can read your key along the way.",

  // Keys and connections
  "settings.secret.present": "Set and stored safely",
  "settings.secret.placeholder": "Paste your key here",
  "settings.secret.help":
    "Your key goes into the keyring of your computer and cannot be viewed afterwards.",
  "settings.secret.save": "Save",
  "settings.secret.replace": "Replace",
  "settings.secret.remove": "Remove",
  "settings.secret.remove_title": "Remove this key?",
  "settings.secret.remove_text":
    "The app can no longer use this service. To continue later, you will need the key again.",
  "settings.secret.remove_confirm": "Remove key",
  "settings.secret.elsewhere":
    "Your stored key belongs to {stored}. The app does not send it to {current}. Paste the key for {current} below. It replaces the stored key.",
  "settings.secret.remove_other": "Remove the stored key",
  "settings.secret.address_first":
    "Fill in the address of the server first. Then you can add the key for it.",
  "settings.test.running": "Testing…",

  // Appearance
  "settings.language": "Language",
  "settings.language.label": "Language of the app",
  "settings.language.system": "Language of your computer",
  "settings.theme": "Theme",

  "settings.return": "Back",
  "settings.return.project": "Back to the project",
  "settings.return.video": "Back to the video",

  // Trends
  "settings.youtube.key": "YouTube key",
  "settings.youtube.why":
    "With it, the app fetches your own long videos and ideas from others. You make the key for free at Google, the owner of YouTube. Without a key you can still work with your own files.",
  "settings.youtube.how": "How do I get a key?",
  "settings.youtube.step1": "1. Create a project",
  "settings.youtube.step1.text":
    'Sign in with your Google account. Google asks for 2-step verification here. Give the project a name, such as TrendKnip, and click "Create". You do not need a billing account.',
  "settings.youtube.step1.open": "Open Google Cloud",
  "settings.youtube.step2": "2. Turn on the YouTube data",
  "settings.youtube.step2.text":
    'Check that your new project is shown at the top and click "Enable". Do this first: otherwise you cannot choose this API in step 3. Do you see "Manage" instead of "Enable"? Then it is already on.',
  "settings.youtube.step2.open": "Open YouTube Data API",
  "settings.youtube.step3": "3. Create the key",
  "settings.youtube.step3.text":
    'At the top, click "Create credentials" and then "API key". A form opens. Google changes it a little now and then, so look for the following:',
  "settings.youtube.step3.name": "You can leave the name as it is.",
  "settings.youtube.step3.api":
    'Google asks which API the key is for ("API restrictions"). This is required. Choose only "YouTube Data API v3". Is it not in the list? Then do step 2 in the same project and reload the page.',
  "settings.youtube.step3.application":
    'Leave "Application restrictions" on "None". The other choices are for websites, servers, and phones. With those, the key does not work in TrendKnip.',
  "settings.youtube.step3.ignore":
    'Do you see a warning about the "OAuth consent screen" or a text about a "service account"? You can ignore both. TrendKnip needs neither.',
  "settings.youtube.step3.create": 'Click "Create".',
  "settings.youtube.step3.open": "Open the page with keys",
  "settings.youtube.step4": "4. Paste the key into TrendKnip",
  "settings.youtube.step4.text":
    'Copy the key Google shows and paste it into the "YouTube key" field. Do not share it with anyone.',
  "settings.youtube.test": "Test key",
  "settings.youtube.test.ok": "The key works.",
  "settings.youtube.test.key_missing": "There is no key yet. Paste it above.",
  "settings.youtube.test.key_invalid":
    "YouTube does not recognise this key. Copy it again and choose Replace.",
  "settings.youtube.test.api_not_enabled":
    "The key is right, but the YouTube Data API is still off. Follow step 2 of the guide and wait a few minutes.",
  "settings.youtube.test.quota_exceeded":
    "The key works, but you have reached the limit for today. You can continue tomorrow.",
  "settings.youtube.test.youtube_error":
    "Not tested yet: YouTube does not give a usable answer right now. Your key may be fine. Try again later.",
  "settings.youtube.test.offline":
    "Not tested yet: YouTube cannot be reached. Check your internet connection and try again.",
  "settings.discover.feed": "Which videos",
  "settings.discover.region": "Country",
  "settings.discover.region.help": "You see what is popular there.",
  "settings.discover.hide": "Hide",
  "settings.discover.short": "Short videos",
  "settings.discover.short.help": "Short videos rarely contain many clips.",
  "settings.discover.short.none": "Do not hide",
  "settings.discover.short.minutes": "Hide shorter than {count} minutes",
  "settings.discover.short.minutes.one": "Hide shorter than 1 minute",
  "settings.discover.live": "Hide live streams",
  "settings.discover.live.help":
    "You cannot cut a broadcast that is still running.",
  "settings.background": "When the window is closed",
  "settings.background.toggle": "Stay active in the background",
  "settings.background.help":
    "The app then stays available through the icon in the menu bar or system tray, and keeps your list up to date. You also quit the app through that icon.",
  "settings.youtube_data": "Data from YouTube",
  "settings.youtube_data.intro":
    "The app refreshes or deletes data about videos within 30 days. You can also delete it yourself.",
  "settings.youtube_data.delete": "Delete all YouTube data",
  "settings.youtube_data.deleted": "The data is deleted.",
  "settings.youtube_data.title": "Delete all YouTube data?",
  "settings.youtube_data.goes": "This goes",
  "settings.youtube_data.goes.videos": "All videos in Discover",
  "settings.youtube_data.goes.marks":
    "Which videos you saved, hid, or have seen",
  "settings.youtube_data.goes.channels":
    "The channels you follow or have hidden",
  "settings.youtube_data.stays": "This stays",
  "settings.youtube_data.stays.projects": "Your projects, clips, and files",
  "settings.youtube_data.stays.topics": "Your topics and popular lists",
  "settings.youtube_data.stays.settings": "Your YouTube key and settings",
  "settings.youtube_data.confirm": "Delete data",

  // Import
  "settings.imports.youtube": "Fetching videos from the internet",
  "settings.imports.youtube.intro":
    "With this, the app fetches a video from Discover or from a link by itself. When it is off, you choose a file on your computer each time.",
  "settings.imports.youtube.toggle": "Fetch videos with yt-dlp",
  "settings.imports.youtube.help":
    "This is not approved by YouTube, so it is off by default.",
  "settings.imports.consent.title": "Read this before you turn it on",
  "settings.imports.consent.terms":
    "Under the YouTube terms you may only download videos if YouTube allows it. This feature does not have that permission, not even for videos with a Creative Commons licence.",
  "settings.imports.consent.risk":
    "YouTube can block your key. Discover then stops working.",
  "settings.imports.consent.rights":
    "For each video you state what right you have to use it. You are responsible for that yourself.",
  "settings.imports.consent.refusal":
    "YouTube regularly refuses a download. The app does not work around that.",
  "settings.imports.consent.alternative":
    "Rather not? Then you choose a video file yourself. Everything else works the same.",
  "settings.imports.consent.cancel": "Leave it off",
  "settings.imports.consent.accept": "I understand, turn it on",
  "settings.imports.cleanup": "Cleaning up",
  "settings.imports.cleanup.intro":
    "Long videos take up a lot of space. Your exported clips always stay.",
  "settings.imports.cleanup.toggle": "Delete source videos automatically",
  "settings.imports.cleanup.days": "Number of days",
  "settings.imports.cleanup.days.help":
    "Counted from the last time you used the video. A video stays as long as you have not exported a clip from it.",

  // AI
  "settings.ai.method": "Way to choose highlights",
  "settings.ai.quick": "Without AI",
  "settings.ai.quick.help":
    "Free and ready right away. Looks at pace, questions, and silences. Nothing leaves your computer.",
  "settings.ai.anthropic": "Claude by Anthropic",
  "settings.ai.anthropic.help":
    "Understands the content well. You pay Anthropic per use and send along the text of the video.",
  "settings.ai.openai": "OpenAI or a similar service",
  "settings.ai.openai.help":
    "Understands the content well. You pay the service per use and send along the text of the video.",
  "settings.ai.gemini": "Gemini by Google",
  "settings.ai.gemini.help":
    "Understands the content well. Use goes through your Google account. You send along the text of the video.",
  "settings.ai.service.anthropic": "Anthropic",
  "settings.ai.service.openai": "OpenAI",
  "settings.ai.service.gemini": "Google",
  "settings.ai.notice.title": "The text of your video leaves your computer",
  "settings.ai.notice.text":
    "With every analysis, the app sends what is said in the video, as text, to {service}. What your channel is about and your wishes for clips go along too, if you filled them in. Picture and sound stay on your computer.",
  "settings.ai.notice.people":
    "If people in the video say something personal or confidential, ask first whether this is allowed.",
  "settings.ai.notice.cost":
    "The service charges your own account and has its own privacy policy.",
  "settings.ai.notice.accept": "Understood, use this AI",
  "settings.ai.key": "Key of the service",
  "settings.ai.key.open": "Create a key on the website",
  "settings.ai.checking": "Checking the connection…",
  "settings.ai.retry": "Check again",
  "settings.ai.status.ok": "Connected",
  "settings.ai.status.bad_key":
    "The service does not accept this key. Copy it again and choose Replace.",
  "settings.ai.status.unreachable":
    "The service cannot be reached. Check your internet connection and the address.",
  "settings.ai.status.no_models":
    "The service answers, but offers no models. Check your account or the address.",
  "settings.ai.status.rate_limited":
    "The service is too busy, or your credit has run out. Check your account or try again later.",
  "settings.ai.status.error":
    "The service gave an unexpected answer. Try again later.",
  "settings.ai.model": "Model",
  "settings.ai.model.choose": "Choose a model",
  "settings.ai.model.help": "This list comes straight from the provider.",
  "settings.ai.address.openai": "Use another service",
  "settings.ai.address.openai.help":
    "For services that work like OpenAI. Leave empty for OpenAI itself.",
  "settings.ollama.get": "Get Ollama",
  "settings.ai.ollama": "Your own AI, at home (Ollama)",
  "settings.ai.ollama.help":
    "Free. Ollama is a program on this computer or on another one in your home. Your text does not go to a company.",
  "settings.ollama.where": "Where does Ollama run?",
  "settings.ollama.here": "On this computer",
  "settings.ollama.elsewhere": "On another computer in my network",
  "settings.ollama.address.help":
    "The name or the number of that computer, such as homeserver or 192.168.1.20. The app adds the rest.",
  "settings.ollama.place.here": "this computer",
  "settings.ollama.connected": "Connected to Ollama on {place}",
  "settings.ollama.text.here":
    "The text of your video stays on this computer.",
  "settings.ollama.text.network":
    "The text of your video goes to {place} and stays within your own network.",
  "settings.ollama.text.away":
    "The text of your video goes to {place}, over the internet.",
  "settings.ollama.no_models": "Ollama has no model yet. Download one below.",
  "settings.ollama.http_only":
    "Ollama on {place} answers, but only without https. That is fine within your own network.",
  "settings.ollama.use": "Use {address}",
  "settings.ollama.not_ollama":
    "Something answers at this address, but it is not Ollama. Check the number after the colon. It is usually 11434.",
  "settings.ollama.silent.here":
    "Ollama was not found on this computer. Install it, start it, and then check again.",
  "settings.ollama.silent": "Ollama on {place} does not answer. Check this:",
  "settings.ollama.check.on": "Is that computer on?",
  "settings.ollama.check.runs": "Does Ollama run there?",
  "settings.ollama.check.host":
    "May other computers use it? Then OLLAMA_HOST is set to 0.0.0.0 in Ollama.",
  "settings.ollama.check.firewall":
    "Does the firewall of that computer let port 11434 through?",
  "settings.ollama.manual": "Open the Ollama manual",
  "settings.next.problem.not_ollama":
    "Another program answers at the address of Ollama.",
  "settings.next.problem.http_only":
    "Ollama only answers without https.",
  "settings.ollama.pull": "Download another model",
  "settings.ollama.pull.help":
    "Find a model on the Ollama website and copy its name. Choose one that is smaller than the memory of your computer. Models with cloud in their name do not work here, because your text would leave your computer.",
  "settings.ollama.pull.start": "Download",
  "settings.ollama.browse": "Browse models",
  "settings.ollama.downloading": "Downloading {model}",
  "settings.ollama.stay": "Stay on this screen until the download is done.",
  "settings.ollama.stop": "Stop download",
  "settings.ollama.failed":
    "{model} was not downloaded. Check the name and your internet connection.",
  "settings.ai.key.not_needed":
    "This service runs on your own computer, so it does not need a key.",

  // What the next analysis uses
  "settings.next.quick": "The next analysis chooses highlights without AI.",
  "settings.next.ai":
    "The next analysis uses {service} with the model {model}.",
  "settings.next.blocked": "The next analysis will not work like this.",
  "settings.next.without_ai": "Continue without AI",
  "settings.next.read": "Read what leaves your computer",
  "settings.next.problem.notice": "First read what goes to this AI.",
  "settings.next.problem.no_key": "A key is still missing.",
  "settings.next.problem.bad_key": "The service does not accept your key.",
  "settings.next.problem.no_model": "Choose a model.",
  "settings.next.problem.model_gone":
    "The provider no longer offers the chosen model. Choose another model.",
  "settings.next.problem.no_models": "There is no model to use yet.",
  "settings.next.problem.unreachable": "The chosen AI cannot be reached.",
  "settings.next.problem.rate_limited":
    "The service is too busy, or your credit has run out.",
  "settings.next.problem.error": "The service gave an unexpected answer.",
  "settings.next.speech": "The next analysis uses the speech model {name}.",
  "settings.next.speech_download":
    "It is not on your computer yet. The app will download it first ({size}).",
  "settings.next.speech_gone":
    "The chosen speech model no longer exists. Choose another model.",

  // Transcription
  "settings.model.label": "Speech model",
  "settings.model.intro":
    "A larger model makes fewer mistakes, but is slower. You download it once.",
  "settings.model.recommended": "Recommended",
  "settings.model.others": "Other models",
  "settings.model.tiny": "Tiny",
  "settings.model.tiny.help": "Very fast, with many mistakes.",
  "settings.model.base": "Small",
  "settings.model.base.help": "Fast, with some mistakes.",
  "settings.model.small": "Standard",
  "settings.model.small.help": "Good balance between speed and quality.",
  "settings.model.medium": "Large",
  "settings.model.medium.help": "Accurate, but slow without a graphics card.",
  "settings.model.large-v3": "Extra large",
  "settings.model.large-v3.help":
    "The most accurate. Only practical with a strong graphics card.",
  "settings.model.large-v3-turbo": "Extra large, faster",
  "settings.model.large-v3-turbo.help":
    "Almost as accurate as the largest model, but faster.",
  "settings.model.face_landmarker": "Finding faces",
  "settings.model.size": "{size} to download.",
  "settings.model.installed": "On your computer ({size}).",
  "settings.model.download": "Download",
  "settings.model.download.label": "Download {name}",
  "settings.model.downloading": "Downloading {name}",
  "settings.model.stop": "Stop",
  "settings.model.stop.label": "Stop downloading {name}",
  "settings.model.background": "You can carry on in the meantime.",
  "settings.model.failed":
    "The download failed. Check your internet connection and try again.",
  "settings.model.delete": "Delete",
  "settings.model.delete.label": "Delete {name}",
  "settings.model.delete.title": "Delete {name}?",
  "settings.model.delete.text":
    "This frees up {size}. You can download the model again later.",
  "settings.model.delete.confirm": "Delete model",
  "settings.model.face": "Keeping faces in view",
  "settings.model.face.intro":
    "A small model finds where faces are, so people stay in view. It does not recognise who someone is.",
  "settings.speech.language": "Language of your videos",
  "settings.speech.language.label": "Spoken language",
  "settings.speech.language.help":
    "Choose a fixed language if the app often gets it wrong.",
  "settings.speech.language.auto": "Detect automatically",
  "settings.speech.speed": "Speed",
  "settings.speech.gpu": "Use the graphics card",
  "settings.speech.gpu.help": "Much faster. Found: {name}.",
  "settings.speech.chip": "Use the graphics chip (experimental)",
  "settings.speech.chip.help":
    "Can be faster on some Macs. The app tries it out first, and only uses the chip if it is faster and hears the same words.",
  "settings.speech.chip.untried":
    "The app tries this with your next video of more than 5 minutes.",
  "settings.speech.chip.chip":
    "With this speech model the chip of this Mac is {gain} times as fast. The app uses it from now on.",
  "settings.speech.chip.slower":
    "With this speech model the chip is not clearly faster on this Mac, so the app keeps using the processor.",
  "settings.speech.chip.different":
    "With this speech model the chip heard other words than the processor, so the app keeps using the processor.",
  "settings.speech.chip.failed":
    "The chip does not work well with this speech model, so the app keeps using the processor.",
  "settings.speech.cpu":
    "The processor of your computer does the work. Only a suitable NVIDIA graphics card makes it faster.",
  "settings.speech.checking": "Looking at your computer…",

  // Clips
  "settings.clips.length": "Length",
  "settings.clips.length.intro":
    "The app looks for moments between these lengths.",
  "settings.clips.shortest": "Shortest clip",
  "settings.clips.longest": "Longest clip",
  "settings.clips.seconds": "In seconds",
  "settings.clips.count": "Number",
  "settings.clips.count.label": "Clips per video",
  "settings.clips.count.help":
    "This is the maximum. A short video gives fewer.",
  "settings.clips.wishes": "Your wishes",
  "settings.clips.topic": "What is your channel about?",
  "settings.clips.topic.help":
    "A few words, not required. An AI looks at this when it chooses moments. If you choose an AI service, this text goes along.",
  "settings.clips.topic.example": "For example: gardening for beginners",
  "settings.clips.wishes.label": "What should the AI look for?",
  "settings.clips.wishes.help": "This only works if you have chosen an AI.",
  "settings.clips.wishes.example": "Mostly look for funny moments",

  // Export
  "settings.export.ratio": "Format",
  "settings.export.ratio.intro":
    "This is the starting point for new clips. You can change it for each clip.",
  "settings.export.ratio.vertical": "Vertical",
  "settings.export.ratio.vertical.help": "9:16, for TikTok, Reels, and Shorts",
  "settings.export.ratio.square": "Square",
  "settings.export.ratio.square.help": "1:1, for a feed",
  "settings.export.ratio.wide": "Horizontal",
  "settings.export.ratio.wide.help": "16:9, for YouTube",
  "settings.export.pauses": "Pauses",
  "settings.export.pauses.intro":
    "Take silences out of new clips, so they sound tighter. You can always change this per clip.",
  "settings.export.pauses.keep": "Leave them",
  "settings.export.pauses.keep.help": "The clip sounds like the video.",
  "settings.export.pauses.long": "Remove long pauses",
  "settings.export.pauses.long.help":
    "Silences of a second or longer. A short breath stays.",
  "settings.export.pauses.all": "Remove all pauses",
  "settings.export.pauses.all.help":
    "Also silences from half a second. Sounds quick, sometimes rushed.",
  "settings.export.folder": "Folder for your clips",
  "settings.export.folder.choose": "Choose another folder",
  "settings.export.folder.reset": "Use the default folder",
  "settings.export.pattern": "File name",
  "settings.export.pattern.label": "How the name is built",
  "settings.export.pattern.example": "Example: {name}",
  "settings.export.pattern.add": "Add:",
  "settings.export.pattern.title": "Title",
  "settings.export.pattern.rank": "Number",
  "settings.export.pattern.ratio": "Format",
  "settings.export.pattern.date": "Date",
  "settings.export.pattern.project": "Project",
  "settings.export.pattern.sample_title": "the-secret-of-good-bread",
  "settings.export.pattern.sample_project": "baking-with-sam",
  "settings.export.pattern.unknown":
    "There is an unknown part between the braces. Use the buttons below.",
  "settings.export.pattern.characters":
    'A file name cannot contain these characters: \\ / : * ? " < > |',
  "settings.export.extra": "Extra",
  "settings.export.srt": "Also save captions separately",
  "settings.export.srt.help":
    "Puts an .srt file next to each clip. Useful for YouTube or another editor.",
  "settings.export.loudness": "Loudness",
  "settings.export.loudness.help":
    "This makes all your clips equally loud. A lower number is quieter.",
  "settings.export.loudness.default": "{level} LUFS (recommended)",
  "settings.export.loudness.level": "{level} LUFS",
  "settings.export.hardware": "Export faster with the graphics card",
  "settings.export.hardware.help":
    "The app first tests whether this works and otherwise uses the processor.",

  // Postiz
  "settings.postiz.where": "Where does your Postiz run?",
  "settings.postiz.intro": "Postiz is a separate service with its own account.",
  "settings.postiz.cloud": "Postiz Cloud",
  "settings.postiz.cloud.help":
    "The easiest way to start. Check the price on the Postiz website first.",
  "settings.postiz.own": "Own server",
  "settings.postiz.own.help":
    "Only if you or someone else installed Postiz yourselves.",
  "settings.postiz.address.help":
    "Usually the address of your Postiz with /api at the end.",
  "settings.postiz.tiktok": "Good to know with your own server",
  "settings.postiz.tiktok.text":
    "For TikTok you need your own TikTok app. Until TikTok has reviewed it, only you can see your posts. At most 5 people can then post per 24 hours, and their accounts have to be private.",
  "settings.postiz.youtube.text":
    "For YouTube you need your own project at Google. With Postiz Cloud you need none of this.",
  "settings.postiz.connect": "Connect",
  "settings.postiz.key": "Postiz key",
  "settings.postiz.key.help":
    "You find it in Postiz under Settings, Developers, Public API.",
  "settings.postiz.open": "Open Postiz",
  "settings.postiz.test": "Test connection",
  "settings.postiz.test.ok": "The connection works.",
  "settings.postiz.test.key_missing": "There is no key yet. Paste it above.",
  "settings.postiz.test.key_invalid":
    "Postiz does not accept this key. Copy it again and choose Replace.",
  "settings.postiz.test.unreachable":
    "Postiz cannot be reached. Check your internet connection and the address.",
  "settings.postiz.test.bad_address":
    "There is no Postiz at this address. Check whether it needs /api at the end.",

  // Storage
  "settings.storage.loading": "Calculating space…",
  "settings.storage.used": "TrendKnip uses {size}",
  "settings.storage.free": "There is still {size} free on your computer.",
  "settings.storage.media": "Source videos",
  "settings.storage.media.help": "Copies of the videos you cut from",
  "settings.storage.work": "Working files",
  "settings.storage.work.help": "Transcripts and other results of analyses",
  "settings.storage.exports": "Clips",
  "settings.storage.exports.help": "Exported clips in the default folder",
  "settings.storage.models": "Models",
  "settings.storage.models.help": "For speech and faces",
  "settings.storage.folder": "Folder on your computer",
  "settings.storage.folder.intro":
    "Your projects and models are here. Do not delete files here yourself, or the app will lose them.",
  "settings.storage.open": "Show folder",

  // About
  "settings.about.version": "TrendKnip {version}",
  "settings.about.ok": "OK",
  "settings.about.missing": "Missing",
  "settings.about.checking": "Checking components…",
  "settings.about.failed": "The check failed. Restart the app.",
  "settings.about.engine": "Processing",
  "settings.about.video": "Video",
  "settings.about.captions": "Captions",
  "settings.about.analysis": "Speech and faces",
  "settings.about.cpu": "Processor",
  "settings.about.report": "Help with a problem",
  "settings.about.privacy": "Privacy and terms",
  "settings.about.licences": "Licences",
  "settings.about.licences.intro":
    "TrendKnip is built with software made by others.",
  "settings.about.licences.show": "View licences",

  // Privacy summary, also shown at the first start
  "settings.privacy.local": "Your videos stay on your computer",
  "settings.privacy.local.text":
    "There is no account and the app does not track what you do. A clip only leaves your computer when you publish it through Postiz.",
  "settings.privacy.youtube": "Discover uses YouTube",
  "settings.privacy.youtube.text":
    "With your key, the app requests information about videos through the YouTube API Services. That way Google sees which countries and topics you ask for. By using TrendKnip you also agree to the YouTube Terms of Service. The Google privacy policy explains how Google handles your data.",
  "settings.privacy.ai": "An AI service only gets text",
  "settings.privacy.ai.text":
    "If you choose an AI service, the text of what is said goes to that service, with what you filled in about your channel and your wishes. The app tells you beforehand. You can also work without such a service.",
  "settings.privacy.people": "People on screen have rights too",
  "settings.privacy.people.text":
    "The app finds where faces are and turns speech into text. Both happen on your own computer, and the app does not recognise who someone is. If people are recognisable, you may still need their consent, especially in the EU and in the US state of Illinois. Ask for it beforehand.",
  "settings.privacy.rights": "You choose what you use",
  "settings.privacy.rights.text":
    "Only use your own videos, or videos for which you have permission or a suitable licence. You are responsible for that yourself.",
  "settings.privacy.full": "Read the full privacy policy",
  "settings.privacy.youtube_terms": "YouTube terms",
  "settings.privacy.google_privacy": "Google privacy policy",
};

export default settings;
