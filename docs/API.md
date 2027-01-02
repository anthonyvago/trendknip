# Internal API

Contract between the interface and the backend. Change this file in the same commit
as the code. The background is in [SPECIFICATION.md, chapter 12](../SPECIFICATION.md#12-data-model-api-and-settings).

## Conventions

- Every path starts with `/api` and needs the header `X-TrendKnip-Token`. Media paths start with `/media/` and carry a signature (`request.app.state.security.sign(path)`), because `<video>` and `<iframe>` cannot send headers. A link works for 5 to 6 hours. It ends at a whole hour, so asking again gives the same link and the browser can keep a picture.
- Times are ISO 8601 in UTC. Durations and positions in a video are seconds as a number.
- Errors: `{"detail": {"code": "snake_case", "message": "English, for logs", ...extra}}`. Raise them with `api_error(status, code, message, **extra)` from `trendknip.api.errors`. The interface translates `error.<code>`. Any route can answer `404 not_found`, `422 invalid_request {fields}`, and `500 internal`.
- `PATCH` and `PUT /settings` merge: fields left out stay the same.
- Blocking work runs in `asyncio.to_thread`.

## Settings

`GET /settings` returns `SettingsOut`; `PUT /settings` takes any part of it.
`422 invalid_settings {fields?}`, and `422 too_many_topics {max, suggested_interval}` when the user's topics do
not fit the quota at a new `discover.interval_hours`.

```ts
interface Settings {
  general: { language: 'nl' | 'en' | null; terms_accepted_at: string | null; onboarding_done: boolean
             ai_notice_accepted: string[]    // servers, such as http://192.168.1.20:11434
             run_in_background: boolean }
  active_provider: 'quick' | 'ollama'   // 'quick' = without AI
  providers: Record<string, { model: string; base_url: string | null }>
  whisper: { model: string; language: string; use_gpu: boolean; use_apple_gpu: boolean; compute_type: string }
  clips: { min_duration_s: number; max_duration_s: number; max_clips: number; extra_instructions: string
           channel_topic: string }
  export: { ratio: Ratio; caption_style: string; pauses: PauseStrength; loudness_lufs: number; prefer_hardware_encoder: boolean
            crf: number; write_srt: boolean; directory: string | null; filename_pattern: string
            default_folder: 'videos' | 'app' | 'ask' }   // without a directory. ask: the hidden folder of before 0.1.2, and the user can be asked
  export_folder: { path: string; suggested: string | null }   // read only: where clips go, and a better place to offer once
  branding: { logo: { id: string; width: number; height: number } | null   // read only, see "Your own look"
            logo_default: boolean; logo_size: number; logo_margin: number; logo_opacity: number
            logo_corner: 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right' }
  discover: { region: string; interval_hours: 2 | 3 | 4 | 6; hide_live: boolean; hide_shorter_than_s: number }
  imports: { youtube_enabled: boolean; youtube_consent_at: string | null; delete_sources_after_days: number | null }
  generate: { comfyui_url: string }   // empty: not set up
  publish: { postiz_url: string }
  appearance: { follow_system: boolean; theme: string; light_theme: string; dark_theme: string }
  updates: { auto_check: boolean; auto_download: boolean; channel: 'stable' | 'beta' }
  keys_present: Record<SecretName, boolean>      // read only: a key for key_servers.current is stored
  key_servers: Record<SecretName, { current: string | null; stored: string | null }>   // read only
  ai_receivers: Record<'ollama',              // read only
                       { server: string | null; needs_notice: boolean }>
  old_keys: string[]                             // read only: stored keys of services that the app no longer uses
}
type SecretName = 'youtube_api_key' | 'postiz_api_key' | 'pexels_api_key' | 'pixabay_api_key'
```

| Route | Purpose |
|---|---|
| `PUT /settings/secrets/{name}` `{value, server?}` | Store a key in the OS keyring, for the server the settings point to now. `server` is the one the user saw (`key_servers.current`); `409 address_changed` if it is another one by now. `422 address_missing` for Postiz without an address, `503 keyring_unavailable`, `422 invalid_key` for characters that no key has. |
| `DELETE /settings/secrets/{name}` | Remove a key, whatever server it is for. Also one of `old_keys`; such a name can only be removed. `503 keyring_unavailable` when it may still be there |

**A key belongs to one server**: the scheme, host, and port it was entered for, such as `https://postiz.example.com`. The app never sends it to another one. When the address changes, `keys_present` becomes false, `key_servers.stored` still names the server of the stored key, and the user is asked for a new key. Going back to the old address makes the stored key work again. A new key replaces the stored one. Keys stored by an older version belong to the address in the settings at that moment, or else to the service itself.

**Addresses** in `providers.*.base_url` and `publish.postiz_url` are checked when they change: `422 bad_address {fields}` for anything but http or https, for a name or password in the address, and for IP addresses in another notation, `422 https_required {fields}` for http outside the user's own network. `503 keyring_unavailable` when an old key cannot be tied to its server first. An address without a scheme gets https.

`generate.comfyui_url` is completed first: `192.168.1.20` becomes `http://192.168.1.20:8188`, and a path is dropped. `422 own_network_only {fields}` for an address on the internet, also with https.

## Sources, jobs, and clips (phase 2)

```ts
interface Source { id: string; type: 'upload' | 'youtube' | 'link' | 'made'; title: string; url: string | null; video_id: string | null
  filename: string | null; channel: string | null; duration_s: number; width: number | null; height: number | null
  fps: number | null; has_audio: boolean; has_video: boolean
  file_state: 'present' | 'pending' | 'removed'      // pending: not downloaded or chosen yet
  size_bytes: number; created_at: string; rights: Rights | null }   // rights: phase 4

interface Job { id: string; source_id: string; status: 'queued' | 'running' | 'failed' | 'done' | 'cancelled'
  current_stage: '' | 'download' | 'prepare' | 'transcribe' | 'highlights' | 'captions'
  paused_until: string | null; is_first: boolean
  // While it waits: its place among those that want the same (1 is next), and the job that is busy there
  place: number | null; waits_for: string | null
  progress: number; error_code: string | null; error: string | null; provider: string
  needed_bytes: number | null; free_bytes: number | null   // with disk_full; needed_bytes includes the 500 MB that stay free
  created_at: string; updated_at: string; started_at: string | null; finished_at: string | null
  framing: { done: number; total: number } | null     // clips framed ahead of time; null once nothing goes on
  clip_count: number; approved_count: number          // approved_count: clips that are kept or exported
  thumbnail_url: string | null; source: Source | null }   // thumbnail_url: signed

interface Clip { id: string; job_id: string; rank: number; start_s: number; end_s: number; duration_s: number
  start_word: number; end_word: number; title: string; hook: string; score: number; reason: string
  status: 'candidate' | 'kept' | 'discarded' | 'exported'; provider: string
  caption_style: string; caption_position: number | null   // distance from the bottom, 0..1; null = style default
  ratio: Ratio; framing: Framing; word_edits: Record<string, string>   // word index -> corrected text
  pauses: PauseStrength; kept_pauses: number[]   // pauses that stay, by the index of the word after each
  cut_fillers: boolean; kept_fillers: number[]   // filler words that stay, by the index of the first word of each
  clear_captions: boolean   // built-in styles keep out of the areas that apps cover. false for clips from before 0.1.1
  logo: boolean | null      // null follows settings.branding.logo_default
  title_card: { show: 'never' | 'start' | 'always'; text: string | null }   // start: the first 4 seconds of the clip, without the pauses that are cut out. null: the title of the clip
  titles: string[]          // suggestions for viewers, at most 3 of 60 characters; title starts as the first
  opening_text: string      // a few words to show at the start, at most 45 characters; may be empty
  description: string; hashtags: string[]   // at most 3, without #
  opening: Opening          // for where the clip starts now; computed, not stored
  payoff_word: number | null   // last word of the sentence that is the point. Clips of older versions have empty texts and null
  voice: { parts: VoicePart[]; script: string | null }   // script: the text to read out. null: opening_text
  exports: Export[] }
interface Opening { text: string; better_start_word: number | null   // a sentence a little later without any of these:
  warnings: ('filler' | 'silence' | 'unclear' | 'slow')[] }          // says nothing, no speech, needs what came before, takes long
type Ratio = '9:16' | '1:1' | '16:9'
type PauseStrength = 'keep' | 'long' | 'all'
interface Pause { word: number; start_s: number; end_s: number; long: boolean }   // word: index of the word after it
interface Filler { word: number; last_word: number; text: string; start_s: number; end_s: number }   // word: index of its first word
interface Framing { mode: 'auto' | 'center' | 'manual' | 'fit'; x: number; y: number }   // x, y: 0..1, manual only

interface TranscriptWord { index: number; text: string; original: string; start: number; end: number }
// Times count from the start of the clip, positions are pixels of the source. The window moves in a straight line
// between keyframes and holds still before the first and after the last. Without a picture there are no segments.
interface CropPath { source_width: number; source_height: number; segments: { start_s: number; end_s: number
  width: number; height: number; keyframes: { t: number; x: number; y: number }[]; fit: boolean; strategy: string }[]
  // faces_unavailable: automatic framing was asked for, but faces cannot be looked for now. The frame is centred
  // framing_failed: the app stopped twice while it looked for faces in this clip
  warning: 'faces_unavailable' | 'framing_failed' | null
  faces: [number, number] | null }   // top and bottom of the faces for most of the clip, as fractions of the frame

interface Export { id: string; clip_id: string; path: string; filename: string; exists: boolean; ratio: Ratio
  is_current: boolean       // false once the clip looks or sounds different from this file
  style: string; size_bytes: number; created_at: string }
interface ExportTask { id: string; clip_id: string; clip_title: string; job_id: string
  for_post: boolean         // part of sending a post, not started by the user
  batch: string | null      // the same for exports that were started together
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled'
  progress: number; error_code: string | null; export: Export | null
  needed_bytes: number | null; free_bytes: number | null }   // with disk_full

interface CaptionStyle { id: string; name: string; builtin: boolean; font: 'Anton' | 'Inter' | 'Archivo'
  size: number              // font size as a fraction of the frame height
  primary: string; accent: string | null; outline: string; outline_width: number; shadow: number
  bold: boolean; all_caps: boolean; position: number    // distance from the bottom, 0..1
  words_per_line: number; animation: 'none' | 'scale' | 'karaoke'; scale_percent: number
  box: { color: string; opacity: number } | null
  css_font_scale: number }  // read only: CSS font-size = size * frame height * css_font_scale, matches libass
```

`start_s`, `end_s`, the words, the crop path, and the pauses are in the time of the source. `duration_s` is the length of the exported clip, so without the pauses that are cut out, and with the introduction of the user.

How pauses are cut out, in the preview and in the export:

- `GET /jobs/{id}/pauses` has every pause in the video. `start_s` to `end_s` is what disappears: the breath around the words is already left out. `long` means that the whole silence lasts a second or more. Two pauses with the same `word` have a sound in between and are one choice.
- They are measured from `audio.wav` of the analysis when first asked for, and kept in `pauses.json` next to it. That takes a few seconds for a video of hours. The clean-up removes `audio.wav` with the video. The saved list then stays in use, also when a newer version of the app has other rules, because a finished clip was made with it. If the video comes back, it is listened to again when something is missing. Without the sound and without a saved list, the list is empty.
- `GET /jobs/{id}/fillers` has every filler word that can be cut out, with the silence around it. A clip with `cut_fillers` loses those with `start_word < word` and `last_word < end_word`, except those in `kept_fillers`, and their words are not in the captions.
- Cuts that overlap, or with less than 0.05 seconds in between, become one.
- A clip loses the pauses with `start_word < word <= end_word` that are `long`, or all of them with `all`, except those in `kept_pauses`.
- **From source to clip:** the time since `start_s`, minus everything cut out before that moment. A moment inside a cut gives the place of the cut. **From clip to source:** the other way around; at a cut, the first moment after it.
- Captions use the time of the clip everywhere, also for grouping. So a caption can run on across a pause that is gone.
- The code is in `pipeline/timeline.py`, `pipeline/pauses.py`, and `pipeline/quiet.py` in the backend, and `features/editor/clipTime.ts` and `pauses.ts` in the interface. `backend/tests/data/timeline.json` tests both sides.

How captions are drawn, in the preview and in the export (`H` is the frame height):

- Line height is `size * H`. The bottom of the last line is `position * H` above the bottom of the frame, but the caption always stays inside the picture, with the outline or `0.12` line height around it. Text is centred, with a margin of `0.03 * H` left and right.
- **Out of the way:** with `clear_captions`, a built-in style, and 9:16, the style gets `position` 0.36 and a side margin of 20% of the width. If that caption area overlaps `faces` by more than 10% of their height at the chin, and no title shows, everything goes up until the area ends 1% above the faces, provided it stays below the top 15%. `caption_position` replaces the height, not the margin. The code and the areas are in `pipeline/safe_area.py` and `features/editor/safeArea.ts`; `backend/tests/data/safe_area.json` tests both.
- `outline_width` and `shadow` are pixels at `H` = 1920. The outline grows outwards. The shadow is black at 50%.
- `box` is one block behind all lines of a caption, `0.12` line height larger than the text on every side. It keeps one size during a caption. With a box there is no shadow.
- A caption ends after `words_per_line` words, after a word that ends a sentence, before a word of another speaker (the voice of the user), and before a pause of more than 0.4 seconds. It stays for at least 0.3 seconds after its last word starts, but never into the next caption.
- `scale`: the spoken word gets the accent colour and is `scale_percent` as large, so its neighbours move sideways. `karaoke`: words fill from the primary to the accent colour until the next word starts.
- **Lines are chosen once per caption**, so nothing jumps while it is spoken. The width of a line counts its longest word at the size it has when it is spoken. Fill lines from the top; then move the last word of a line down as long as that makes neighbouring lines more equal, by more than half a pixel.
- **A word that does not fit** on a line makes the whole caption smaller, down to 60% of the size. If that is not enough, the word is cut after the last letter that fits.
- Only Latin letters and punctuation are measured in the font. For other characters the fonts come from the computer, so both sides count with half a line height, `0.95` for Chinese, Japanese, Korean, and emoji, and nothing for accents.
- A caption with Hebrew, Arabic, or another script that runs to the left has no effects per word, because they would put its words in the wrong order. It is shown in the primary colour.
- The code is in `backend/trendknip/pipeline/caption_layout.py` and `frontend/src/features/editor/captions/layout.ts`; `frontend/e2e/captions.spec.ts` compares pictures of both.
- Weights are 400 and 700 without kerning. Inter stays at optical size 14 (`font-optical-sizing: none`), and Anton has one weight.

| Route | Purpose |
|---|---|
| `POST /sources/import` `{path, import_id?, again?}` | Copy a local file chosen in the system dialog. `409 already_added` `{source_id, job_id}`: a file with this name and size is here already; `again: true` adds it anyway. `415 unsupported_format`, `422 no_audio`, `422 unreadable_media`, `507 disk_full` |
| `GET /sources/importing/{import_id}` → `{progress}` | How far the copy is, 0..1. null: not started, or finished. `import_id` is made up by the caller |
| `DELETE /sources/importing/{import_id}` | Stop the copy. `POST /sources/import` then answers `409 cancelled` and leaves nothing behind |
| `POST /sources/upload?again` (multipart `file`) | The same for a dropped or browser file |
| `POST /sources/{id}/subtitles` `{path}` | Attach an `.srt`; transcription is skipped. `422 bad_subtitles` |
| `GET /sources`, `GET /sources/{id}`, `DELETE /sources/{id}` | Lists are complete, newest first. `GET /sources` leaves out videos from the feed whose analysis was never started. `DELETE` removes the media, jobs, and clips, never exported files or posts. `409 busy` while a job runs |
| `GET /sources/{id}/posts` → `Publication[]` | Posts with clips of this source that still wait in Postiz: drafts, posts on their way there, and scheduled posts whose moment has not passed |
| `POST /jobs` `{source_id, confirm_large?, without_ai?}` → `201 Job` | Start the analysis with the current settings. The job keeps its own copy of them. `without_ai` chooses moments without AI for this job only. A source can have several jobs; each has its own clips, and an earlier one never changes. The transcript of an earlier job is used again when the speech model, the language, and the file are the same. `404 source_not_found`. `409 ai_notice_required` `{provider, server}`: text would go to a server that is not in `general.ai_notice_accepted`; show `AiNotice` and start again. Another address is another server, also in the own network. Only a server on this computer needs no notice. Older versions stored the name of the provider; that counts for the address in the settings at that moment. `409 ai_model_missing` `{provider}`: no model is chosen |
| `GET /jobs`, `GET /jobs/{id}` | All jobs, newest first. Several can be `running`. A job is `queued` whenever it waits for its turn, also halfway: `current_stage` is then the step it waits for, and `progress` what is done. `paused_until`: a website refused another download, and this one is tried after that moment. `is_first`: the user put it before the others, also after a restart |
| `POST /jobs/{id}/first` → `Job` | Let a waiting job go before all others in every lane. What is running goes on. `409 job_not_waiting` |
| `GET /jobs/{id}/events` | SSE: `snapshot` (Job), `progress` `{stage, stage_progress, overall, detail, seconds_left, thinking}`, `waiting` `{stage}` (waits for its turn to do this step), `done`, `failed` `{error_code, error}`, `cancelled`, `heartbeat`. `detail`: `model_download` while the speech model is fetched, `thinking` while an AI works, else null. `seconds_left`: for this step, null until that can be said honestly. `thinking`, every 3 seconds: `{part, parts, seconds, model, server}`, with how long the AI has been busy with this part. The stream ends after `done`, `failed`, `cancelled`, or the snapshot of a job that has ended |
| `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` | A running job answers `running` until it has stopped, then the `cancelled` event follows. A waiting job is `cancelled` at once. Retry resumes at the stage that stopped. Parts of the text that an AI already judged are not sent again. While there are no clips yet it takes over the current settings, because a missing key or model is fixed there; then the same `409` answers as for a start apply. `409 job_not_active`, `409 job_active` |
| `GET /jobs/{id}/clips` | Ranked |
| `GET /jobs/{id}/media` → `{video_url \| null, progress \| null}` | Signed path for the player. Not every webview plays mkv, webm, HEVC, or 10-bit video, so those get a copy in H.264 of at most 720p. `video_url` is null while it is being made: ask again. Because of that copy, place the crop with fractions of `source_width` and `source_height`. `404 media_missing` |
| `/media/source/{id}`, `/media/thumbnail/{id}` | Signed. The id of a job or a source. Supports ranges. `404 media_missing`, `409 not_ready` while a playable copy is being made |
| `GET /jobs/{id}/words` → `TranscriptWord[]` | The whole transcript, for choosing a part by hand. `409 media_missing` when it is gone |
| `POST /jobs/{id}/clips` `{start_word, end_word}` → `201 Clip` | A clip of a part the user chose, after the others. `provider` is `own` and there is no score. A job that ended with `no_clips` becomes `done`. `409 job_not_done`, `409 media_missing`, `422 bad_range` |
| `GET /clips/{id}` | |
| `PATCH /clips/{id}` | Any of `start_word`+`end_word`, `start_s`+`end_s`, `title`, `status`, `caption_style`, `caption_position`, `ratio`, `framing`, `logo`, `title_card`, `voice` (replaces all of it, see [Your own voice](#your-own-voice)), `pauses`, `kept_pauses` and `kept_fillers` (replace the list), `cut_fillers`, `clear_captions`, `word_edits` (replaces all edits; an empty text leaves the word out of the captions). An empty `title` keeps the earlier one. `end_word` is the last word of the clip. Times snap to words. A clip that is trimmed back to the words the analysis chose gets its original cut again. `status` cannot be set to `exported`: an export does that, unless the clip or its status changed in the meantime. `422 bad_range`, `422 unknown_style` |
| `GET /clips/{id}/words?context_s=30` → `TranscriptWord[]` | Words of the clip plus context on both sides, for trimming |
| `GET /jobs/{id}/pauses` → `Pause[]` | Every pause in the video that can be cut out |
| `GET /jobs/{id}/fillers` → `Filler[]` | Every filler word in the video that can be cut out |
| `GET /clips/{id}/crop-path` → `CropPath` | For the saved range, ratio, and framing. The first time takes a few seconds with `auto`. `409 media_missing` |
| `POST /clips/{id}/export` → `202 ExportTask` | Renders the clip as it is saved now, in the background, one at a time. Asking again while the same export waits gives the same task. `409 media_missing`, `422 unknown_style` |
| `POST /jobs/{id}/export` → `202 {tasks: ExportTask[], skipped}` | Renders every approved clip, one after another. `skipped`: clips that already have a file that matches. `507 batch_disk_full` `{needed_bytes, free_bytes}` when they do not all fit; then nothing starts. `409 media_missing`, `422 unknown_style`, `404 job_not_found` |
| `POST /exports/batches/{batch}/cancel` → `ExportTask[]` | Cancels what is not finished yet. An export that a post waits for as well goes on, outside the batch |
| `POST /exports/folder` → `{show}` | Makes the folder for clips when needed. `show`: its newest clip, or the folder itself while it is empty; showing that in Finder or Explorer opens the folder. `409 folder_unavailable` |
| `GET /exports/tasks`, `POST /exports/tasks/{id}/cancel` | Poll while a task is active |
| `GET /exports/{id}/media` → `{video_url}` | Signed path of an exported file. Only when it is unchanged, and in the current folder for exports or one of the default ones. `404 media_missing` |
| `GET /caption-styles` → `CaptionStyle[]` | The built-in styles, then those of the user (phase 6) |
| `GET /ai/providers` → `{name, available, detail_code, models: {id, name}[]}[]` | `detail_code`: `ok`, `unreachable`, `no_models`, `error`, `not_ollama` (another program answers) and `http_only` (https at a server in the own network that only has http). `GET /ai/providers/{name}` does this for one provider. Ollama models that run in the cloud are left out. Providers do not follow redirects (`unreachable`), and use no proxy for the own network |
| `POST /ai/ollama/pull` `{model}` | `422 cloud_model`. SSE: `progress` `{completed, total, status}`, `done`, `failed` `{error_code}`. Closing the connection stops the download |
| `GET /models` → `Model[]`, `POST /models/{id}/download` → `202 Model`, `DELETE /models/{id}` | `Model = {id, kind: 'speech' \| 'face' \| 'voice', size_bytes, installed, recommended, download: {progress, error_code} \| null, chip: {outcome: 'chip' \| 'slower' \| 'different' \| 'failed', gain: number \| null} \| null}`. `chip` says how the trial of a Mac's graphics chip ended. For speech models `id` is the value of `whisper.model`. Poll while `download` is set without an `error_code`. `DELETE` also stops a download. `409 busy` when a running job uses the model |
| `GET /health` → `{status, version, busy, work}` | `work`: what is running, any of `import`, `create`, `analysis`, `export`, `voice`, `post`, `model_download` (not the voices that the app gets by itself), `ytdlp_update`. `busy`: whether that is anything. An app update waits for it, and closing the app asks first (SPECIFICATION.md, 5.5). A job that only waits until `paused_until` does not count. New kinds of work are added in `backend/trendknip/activity.py` |
| `GET /system` | What this computer can do: versions, graphics card, hardware encoding |
| `GET /storage` → `{root, free_bytes, media_bytes, work_bytes, exports_bytes, models_bytes}` | `work_bytes`: also what videos from a prompt are made of, with the voices that read ahead |

Every `507 disk_full` has `needed_bytes`, including the 500 MB that stay free, and `free_bytes`. A model download that stopped for that reason has them too.

Export task error codes: `disk_full`, `export_failed`, `folder_unavailable`, `voice_missing` (a recording is gone), `internal`. An unknown id gives `404 not_found`.

Job error codes: `rights_required`, `bad_subtitles`, `no_speech`, `no_clips`, `model_missing`, `model_download_failed`, `ai_ollama_unreachable`, `ai_model_missing`, `ai_model_slow` (Ollama did not answer in time), `ai_ollama_settings` (a quantized cache without flash attention), `ai_model_unusable` (does not fit or work on this computer), `ai_bad_answer`, `media_missing`, `disk_full`, `ffmpeg_failed`, `crashed` (the app stopped twice during this job), `internal`.

`Clip.reason` of a clip that was chosen without AI (`provider: 'quick'`) is a list of codes instead of a sentence, for example `quick:question,number,ending`. There is always at least one:

| Code | The clip |
|---|---|
| `question` | opens with a question |
| `number` | opens with a number |
| `signal` | opens with a word that shows something is at stake, such as "never" or "kwijt" |
| `contrast` | opens with something against what a viewer expects |
| `ending` | ends with a strong sentence |
| `pause` | ends where the subject ends |
| `length` | has none of the above |
| `pace` | is spoken faster than the rest of the video (only clips of older versions) |

## Discover (phase 3)

```ts
interface FeedVideo { video_id: string; title: string; channel_id: string; channel_title: string; thumbnail_url: string
  published_at: string; duration_s: number; view_count: number | null; license: 'youtube' | 'creativeCommon'
  live_state: 'none' | 'live' | 'upcoming'; language: string | null; is_new: boolean
  mark: 'seen' | 'saved' | 'hidden' | null; url: string
  clip_count: number }
interface FeedSource { id: string; kind: 'popular' | 'topic' | 'channel'; label: string; enabled: boolean
  own: boolean                                       // the channel of the user
  params: { region?: string; category_id?: string; query?: string; channel_id?: string }
  last_synced_at: string | null; last_error: string | null }   // last_error: an error code
interface HiddenChannel { channel_id: string; channel_title: string | null }   // null: title older than 30 days
```

A popular list has an empty `label`; the interface names it after its country and category. A
source without `region` follows `settings.discover.region`, and answers carry that region.

| Route | Purpose |
|---|---|
| `GET /discover/feed?source&region&category&days&min_duration_s&language&license&view&cursor&limit&as_of` → `{items: FeedVideo[], next_cursor, total}` | `source`: a `FeedSource.id`. `days`: published in the last n days. `min_duration_s` replaces the setting `hide_shorter_than_s`. `language`: `nl` also matches `nl-NL`; videos without a known language drop out. `region`: the country of the source; leaves out followed channels. `view`: `mine` (channels with `own`: videos without clips first, then the newest), `default` (without hidden videos and channels, and without the user's own channels unless `source` names one), `saved`, `hidden`. The last two ignore `source` and `region`, and what the settings hide. `as_of` (time) keeps the list still while reading. `422 bad_cursor` |
| `GET /discover/status?since&view&source&region&category&days&min_duration_s&language&license` → `{has_key, syncing, last_synced_at, last_error, next_sync_at, new_count}` | `view`: `default` or `mine`. `new_count`: videos in that view, with the same filters as the feed, first seen after `since`. `quota_exceeded` disappears by itself when the quota starts again, and `next_sync_at` is that moment. `last_error`: `offline`, `quota_exceeded`, `key_invalid`, `api_not_enabled`, `youtube_error` |
| `POST /discover/sync` → `202` | `409 key_missing`, `429 quota_exceeded` |
| `GET, POST /discover/sources`, `PATCH, DELETE /discover/sources/{id}` | `POST {kind, label?, params, own?}` → `201`. A source that is already there comes back instead: `200` when it was on (nothing is fetched), `201` when it was paused and goes on again. YouTube decides the label of a channel. `PATCH`: any of `label`, `enabled`, `params`, `own`. Adding, resuming, or changing `params` starts a sync of that source. Other `params` empty the list at once. No region equals the region of the settings. `422 too_many_topics {max, suggested_interval: number \| null}`, `422 invalid_source`, `404 source_not_found`, `404 channel_not_found` (accepts a channel ID, @handle, or URL in `params.channel_id`), `chart_not_found` as `last_error`. Adding a channel asks YouTube, see the errors below |
| `PUT /discover/videos/{id}/mark` `{state \| null}`, `POST /discover/seen` `{video_ids}` | `204`. Taking a mark away with `null` leaves the video seen |
| `GET /discover/videos/{id}` → `FeedVideo & {embed_url, credit}` | `credit`: string or null, exactly as it is stored when the user chooses Creative Commons. `embed_url`: signed local page around the official player. `404 video_not_found` |
| `PUT, DELETE /discover/hidden-channels/{channel_id}`, `GET /discover/hidden-channels` → `HiddenChannel[]` | `PUT` and `DELETE` have no body |
| `GET /discover/quota` → `{search: {used, limit, reserved}, general: {used, limit}, resets_at, max_topics: Record<interval, number>}` | |
| `GET /discover/categories?region` → `{id, title}[]` | Asks YouTube, see the errors below |
| `GET /discover/regions` → `string[]` | Codes of the countries with their own YouTube. Asks YouTube, see the errors below. Without a key the interface uses its own list |
| `POST /discover/test-key` → `{ok, code}` | `ok`, `key_missing`, `key_invalid`, `api_not_enabled`, `quota_exceeded`, `offline`, `youtube_error` |
| `DELETE /discover/data` | `204`. Remove videos, marks, followed channels, and hidden channels. Topics and popular lists stay |

Routes that ask YouTube directly fail with `409 key_missing`, `403 key_invalid`, `403 api_not_enabled`,
`429 quota_exceeded`, `503 offline`, or `502 youtube_error`.

Another `discover.region` empties the lists of the sources without their own region. After a
change of the region or of the YouTube key, the interface calls `POST /discover/sync`.

## From trend to clip (phase 4)

```ts
interface Rights { basis: 'own' | 'permission' | 'creative_commons' | 'made'; note: string; attribution: string; confirmed_at: string
  // What the user adds to a video of someone else. null: did not say, []: nothing yet
  contribution: ('voice' | 'intro' | 'own_material')[] | null }
interface ImportEstimate { duration_s: number | null; estimated_bytes: number | null   // null: the website does not say
  free_bytes: number; needs_confirmation: boolean }
```

| Route | Purpose |
|---|---|
| `PUT /sources/{id}/rights` `{basis, note?, attribution?, contribution?}` → `Source` | `422 note_required` (permission), `422 license_not_cc`. Leaving out `note` or `attribution` keeps the earlier text while `basis` stays the same. `<` and `>` disappear from the attribution, because YouTube refuses them. For Creative Commons the attribution is always the one the app fills in |
| `POST /discover/videos/{id}/source` `{basis, note?, contribution?}` → `Source` | Create or reuse the source of a feed video, rights included. The same errors, and `404 video_not_found` |
| `GET /discover/videos/{id}/import-estimate`, `GET /sources/{id}/import-estimate` → `ImportEstimate` | Calculated from the duration, without contacting YouTube, so it may be shown before any click. Show the size as "about" |
| `POST /sources/{id}/file` `{path}` → `Source` | Choose a file for a source that has none. Rights and video details stay. The errors of `/sources/import`, `409 file_present`, `409 busy` while a job uses the source, `422 file_mismatch` when there are clips and the length differs. Continue with `POST /jobs/{id}/retry` |
| `POST /jobs` | Adds `409 rights_required` (local files too), `409 file_required` (no file, and the module is off or it is a file of the user), `422 license_not_cc` (chosen as Creative Commons, but YouTube now reports another licence and there is no file yet), `409 confirm_large` and `507 disk_full` (both with the fields of `ImportEstimate`), `409 busy` while a file is being attached |
| `POST /jobs/{id}/retry` | The same extra errors, because a retry also starts an analysis |

### Pasted links

```ts
interface CheckedLink { link_id: string; url: string; site: string; title: string; channel: string | null
  duration_s: number | null; estimated_bytes: number | null   // null: the website does not say
  thumbnail: null; license: 'CC BY' | 'CC BY-SA' | 'CC0' | null   // only a licence that allows clips
  credit: string | null          // exactly as it is stored when the user chooses Creative Commons
  is_youtube: boolean; project_job_id: string | null }        // the latest analysis of this video
```

| Route | Purpose |
|---|---|
| `POST /links/check` `{url}` → `CheckedLink` | Look up a link, only after a click. Can take a minute. `url` in the answer is the permanent address, or the pasted one when the website names none. Closing the connection stops the lookup. Without `https://`, or with `http://`, the app uses `https`. A YouTube video that the feed knows gives an answer without contacting YouTube |
| `POST /links/{link_id}/source` `{basis, note?, contribution?}` → `Source` | Create or reuse the source, rights included. `422 note_required`, `422 license_not_cc`, `404 link_expired`: look it up again |

Errors of `check`: `409 module_off`, `409 link_busy` (another link is being looked up), `409 youtube_paused` `{paused_until}` (YouTube refused a video a short time ago, and the app leaves it alone until then), `409 busy` (yt-dlp is being updated), `422 bad_link` (no usable public `https` address), `422 link_not_supported`, `422 link_is_playlist`, `503 site_unreachable` (the website does not exist or gives no answer), `503 offline` (no network), and with `422` `no_audio` and the refusals below. For another website than YouTube, `site_refused` takes the place of `youtube_refused`, in jobs as well.

`Source.type` is `link` for a video from another website; `video_id` is then null. A link to sound without picture works, like a sound file from the computer. From here on everything is the same as for a video from the feed.

The import module is on when `imports.youtube_enabled` is true **and** `imports.youtube_consent_at` is set.

Extra job error codes: `youtube_refused`, `site_refused`, `link_not_supported`, `video_private`, `video_members_only`, `video_paid`, `video_unavailable`, `video_drm`, `video_age_restricted`, `video_content_warning`, `video_is_live`, `download_failed`, `site_unreachable`, `no_audio`, `license_changed` (chosen as Creative Commons, but the website now reports another licence: the user can choose another right), `file_mismatch` (the clips were made from a video of another length). All of them offer **Choose file**. A job can also fail with `file_required`, and with `confirm_large` when the real size is larger than the estimate, or was unknown. For a pasted link, `GET /sources/{id}/import-estimate` then gives the real size, as far as it is known: ask, then `POST /jobs` again with `confirm_large`.

## Publish (phase 5)

```ts
interface Channel { id: string; name: string; provider: string; picture: string | null; disabled: boolean
  refresh_needed: boolean; supported: boolean; text_limit: number; title_limit: number | null }
interface Publication { id: string; export_id: string; clip_id: string; clip_title: string; integration_id: string
  channel_name: string; provider: string; mode: 'draft' | 'schedule' | 'now'; content: string; title: string
  settings: Record<string, string | boolean>; own_contribution: string
  scheduled_at: string | null; status: 'pending' | 'uploaded' | 'draft' | 'scheduled' | 'published' | 'failed'
  progress: number | null          // 0..1 while the clip is uploading
  error_code: string | null; error: string | null   // error: the text of Postiz or the platform, if any
  retry_at: string | null          // only with rate_limited
  remote_url: string | null; created_at: string
  clip_changed: boolean }          // the clip is different now than in this post; only set by the calendar and GET /publish/{id}
interface PublishItem { clip_id: string; integration_id: string
  content: string                  // the final text, hashtags and attribution included
  title?: string; settings?: Record<string, string | boolean>
  scheduled_at?: string }          // its own moment, instead of that of the request
```

| Route | Purpose |
|---|---|
| `POST /publish/test` → `{ok, code}` | `ok`, `key_missing` (also when the stored key is for another server), `key_invalid`, `unreachable`, `bad_address`, `https_required`, `postiz_error` |
| `GET /publish/channels` → `Channel[]` | Same codes as errors: `502` for `unreachable` and `postiz_error`, `422` for `bad_address` and `https_required`, otherwise `409` |
| `POST /publish/suggest` `{clip_id, provider}` → `{title, content, hashtags, attribution}` | `content` ends with `attribution` when the rights require it, and does not contain the hashtags. `hashtags`: `string[]`, with `#` |
| `POST /publish/validate` and `POST /publish` `{mode, scheduled_at?, confirmed?, own_contribution?, items: PublishItem[]}` | `validate` → `{problems: {index, field, code, limit?}[]}`. `publish` → `202 Publication[]`; `422 validation_failed {problems}`, `409 not_confirmed` for `now` |
| `POST /publish` with `{replaces: id, accept?: string[]}` as well | Sends a changed version of a post: one item, for the same clip and channel. Checks everything, deletes the earlier post in Postiz, and only then makes the new one. The answer is a new publication, and the earlier one is gone. Risks `unknown_outcome` and `remote_missing`: as for a retry. `409 already_published`, `409 being_published` (`now`, or less than 2 minutes before its moment), `409 busy`, `422 invalid_request` (another clip or channel). `validate` takes `replaces` too, so the earlier post does not count as a duplicate |
| `GET /publish/{id}` → `Publication` | Poll while `pending` or `uploaded` |
| `POST /publish/{id}/retry` `{accept?: string[]}` → `Publication` | Continues at the step that failed. `409 not_failed`, `409 busy`, `422 validation_failed {problems}` when the clip, rights, channel, or export changed. `409 duplicate {publication_id}` when another publication of the same clip and channel is being sent, unknown, or not failed; cannot be accepted. Risks: see below |
| `DELETE /publish/{id}` → `204` | Also removes the post from Postiz. Errors: those of the connection, `409 unknown_outcome` when the post cannot be found with certainty, `409 busy`. For a post that is online: `409 already_published {publication}`, nothing is deleted |
| `DELETE /publish/{id}?local_only=true` → `204` | Removes the publication here only and never contacts Postiz. `409 busy` |
| `GET /publish/calendar?from&to&refresh` → `Publication[]` | `from` inclusive, `to` exclusive. The moment of a publication is `scheduled_at ?? created_at`. `refresh=true` first asks Postiz for the status; requests at the same time share one refresh |

Risks of a retry: the answer is `409` with the next code that is not in `accept`, one at a time.

| Code | The user accepts that |
|---|---|
| `unknown_outcome` | the post may be online already, and would then be there twice |
| `remote_missing` | the post was deleted in Postiz, and is made again |
| `date_in_past` | the planned time passed, and it is posted right away |
| `not_confirmed` | it is posted right away, although "post now" failed more than 10 minutes ago |

Limits count UTF-16 units, as Postiz does (`text.length` in JavaScript). Only the title of YouTube counts characters (`[...title].length`).

A call to Postiz takes at most 30 seconds, or 60 when a post is made. Text with control characters or broken Unicode, and other malformed requests: `422 invalid_request {fields}`.

`problems[].index` points into `items`; `-1` is about the whole request. `field`: `clip_id`, `integration_id`, `content`, `title`, `attribution`, `own_contribution`, `scheduled_at`, or `settings.<name>`.

Problem codes: `not_exported` (and the source is gone, otherwise the clip is exported first), `clip_not_approved`, `rights_required`, `attribution_required` (`content` must contain the attribution stored with the rights), `attribution_not_shown` (field `settings.post_type` or `settings.content_posting_method`: an Instagram story and TikTok `UPLOAD` drop the text), `own_contribution_required`, `text_too_long`, `title_required`, `title_too_long`, `forbidden_characters` (YouTube refuses `<` and `>`), `file_too_large` (`limit` in bytes), `date_in_past`, `date_too_far` (at most 365 days ahead), `date_required`, `channel_disabled` (also gone, or to be reconnected), `channel_unsupported`, `setting_required`, `duplicate` (this clip is already on its way to this channel, or the same post exists). Only for a retry: `export_changed` (the chosen video is gone, or the clip changed since).

Required settings, for drafts too. The backend adds `__type` and the title:

| Provider | Settings |
|---|---|
| `youtube` | `type`: `public`, `unlisted`, `private` |
| `instagram`, `instagram-standalone` | `post_type`: `post`, `story` |
| `tiktok`, `tiktok-business` | `privacy_level`: `PUBLIC_TO_EVERYONE`, `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR`, `SELF_ONLY`; `duet`, `stitch`, `comment`, `brand_content_toggle`, `brand_organic_toggle`: boolean; `content_posting_method`: `DIRECT_POST`, `UPLOAD` (to the inbox of the TikTok app, without the text) |
| `facebook`, `linkedin`, `linkedin-page` | none |

A problem with `scheduled_at` has the index of the item when that item has its own moment.

Error codes of a failed publication: `unknown_outcome` (the post may exist or be online; `error` can be empty), `interrupted` (the app closed before it was sent), `rate_limited`, `postiz_refused`, `platform_failed`, `remote_missing` (deleted in Postiz), `export_changed`, `not_exported`, those of an export task, `file_too_large`, `date_in_past`, `internal`, and the connection codes above. A post with mode `now` stays `scheduled` until a refresh sees that the platform published it. A draft that the user plans in Postiz becomes `scheduled`, with that moment.

### Posting without Postiz

```ts
interface PostTexts { title: string; content: string   // content: complete, with credit and hashtags
  edited: boolean; attribution: string; title_limit: number | null; text_limit: number }
```

`platform`: `youtube`, `tiktok`, `instagram`, `facebook`, `linkedin`; another one: `422 invalid_request`.

| Route | Purpose |
|---|---|
| `GET /publish/texts/{clip_id}/{platform}` → `PostTexts` | The texts of the user, or else a suggestion |
| `PUT /publish/texts/{clip_id}/{platform}` `{title, content}` → `PostTexts` | Remembers them |
| `DELETE /publish/texts/{clip_id}/{platform}` → `PostTexts` | Back to the suggestion |
| `POST /publish/by-hand` `{clip_id, platform, posted_at}` → `201 Publication` | The user posted the clip. Sends nothing. The publication is `published`, with an empty `integration_id`. The same file on the same platform again corrects the date. `409 not_exported`, `422 date_in_future` |

## Results

```ts
interface Figures { views: number | null; engaged_views: number | null   // as YouTube Studio shows them, typed in by the user
  viewed_percent: number | null; average_percent: number | null }        // 0..100, 0..1000
interface ResultRow { clip_id: string; channel_id: string   // '' for a clip uploaded without Postiz
  clip_title: string; source_title: string; published_at: string | null; remote_url: string | null; figures: Figures | null }
interface Comparison { subject: 'question' | 'opening' | 'text' | 'voice' | 'pauses' | 'length' | 'score'
  metric: 'viewed_percent' | 'average_percent'; verdict: 'too_few' | 'unclear' | 'first' | 'second'
  first_count: number; second_count: number               // first: has the trait, or the lower half
  first_median: number | null; second_median: number | null; split: number | null
  older: 'first' | 'second' | null }                      // the group that is mostly older
```

| Route | Purpose |
|---|---|
| `GET /results` → `{enough, step, channels: {channel_id, channel_name, rows: ResultRow[], filled, comparisons: Comparison[]}[]}` | YouTube clips that are online, and exported clips. `enough`: clips needed for the first comparison, `step`: how many more for each next one, `filled`: clips with a percentage |
| `PUT /results` `{clip_id, channel_id, figures}` → `204` | Replaces all figures of the clip. Only empty ones: forgotten. `404 not_found`, `422 invalid_request` |

## Customise (phase 6)

```ts
interface Theme { id: string; name: string; mode: 'dark' | 'light'
  colors: Record<'bg' | 'surface' | 'text' | 'muted' | 'accent' | 'onAccent' | 'good' | 'bad', string>
  shape: { radius: number }; type: { scale: number }; density: 'comfortable' | 'compact' }
interface Problem { field: string; code: string }   // field: 'colors.bg', or '' for the whole file
```

The interface makes the ID of a new item: `user-` and 8 to 32 of `a-z0-9`. Importing never replaces an item: a taken ID or name becomes a new one. The rules for every field are in `backend/trendknip/customise/{themes,styles}.py`.

| Route | Purpose |
|---|---|
| `GET /themes` → `Theme[]`, `PUT /themes/{id}`, `DELETE /themes/{id}` | The user's own themes. The built-in ones are part of the interface. Deleting a theme or style in use puts the default back in the settings |
| `PUT /caption-styles/{id}`, `DELETE /caption-styles/{id}` | Built-in styles are read only: `409 builtin`. `builtin` and `css_font_scale` are ignored and not returned |
| `POST /themes/import` `{path}`, `POST /themes/{id}/export` `{path}` | JSON file `.trendknip-theme`. `422 bad_theme {problems}` |
| `POST /caption-styles/import` `{path}`, `POST /caption-styles/{id}/export` `{path}` | JSON file `.trendknip-style`. `422 bad_style {problems}` |
| `GET /updates` → `{ytdlp: {active, bundled, latest, update_available, rejected, previous, state, error_code, checked_at}}` | Versions as text. `latest` and `checked_at` are null before the first check, `previous` is null when there is nothing to go back to. `rejected`: the user went back from `latest`, so it is not installed by itself. `state`: `idle`, `checking`, `installing`, `testing`. `error_code` of the last action: `offline`, `disk_full`, `update_bad_hash`, `update_test_failed`, `update_failed` |
| `POST /updates/ytdlp` `{action: 'check' \| 'update' \| 'rollback'}` → `202`, the same answer as `GET /updates` | Poll `GET /updates` until `state` is `idle`. `409 busy` while a video is processed or another action runs, `409 no_previous_version` |
| `POST /reports` `{path}` → `204` | Save an error report (`.txt`) the user can read first. No keys, transcripts, or titles |

Files: `404 file_missing`, `404 not_found`, `422 wrong_file_type {expected}`, `422 cannot_read`, `422 cannot_write`. Problem codes: `not_json`, `too_large`, `not_an_object`, `unknown`, `missing`, `bad_color`, `bad_number`, `bad_choice`, `bad_flag`, `bad_name`, `bad_id`.

## Your own look

| Route | Purpose |
|---|---|
| `GET /branding/logo` → `{id, width, height, url} \| null` | `url` is signed |
| `POST /branding/logo` `{path}` → `201`, the same | Copies the picture. `404 file_missing`, `422 logo_not_png`, `logo_too_large`, `logo_damaged`, `cannot_read`. The earlier logo stays when a new one is refused |
| `DELETE /branding/logo` → `204` | |

How they are drawn, in the preview and in the export (`W` × `H` is the frame, `S` its short side):

- **Free area.** When `H > W`: 0.15 `H` at the top, 0.35 `H` at the bottom, 0.06 `W` on the left, and 0.18 `W` on the right stay free. Otherwise the whole frame can be used.
- **Captions area:** the smallest rectangle around every caption of the clip, outline included. The logo and the title stay 0.02 `S` away from it.
- **Logo.** Its longest side is `logo_size * S`, and it stands `logo_margin * S` from the free area in its corner. Sizes and places are rounded to even pixels. When it touches the captions area it moves right above or below it: inside the free area if possible, otherwise the shortest way, at least 0.03 `S` from the edge. Without room it gets smaller, and below 0.03 `S` it is left out.
- **Title.** A caption without animation, at 0.8 times the size of the style, between 0.03 and 0.07 `H`. It takes the first row from the top with room at that size, beside the logo if they do not touch. Otherwise it takes the first row that is free over the full width, at 1, 0.9, 0.8, 0.7, or 0.6 times that size, with at most three lines. If that never fits, words are left out at the smallest size, and `…` follows.
- The logo is below the title, and both are below the captions.
- The code is in `backend/trendknip/pipeline/brand_layout.py` and `frontend/src/features/editor/branding/layout.ts`. `backend/tests/data/brand_cases.json` holds both to the same answers, and `frontend/e2e/branding.spec.ts` compares pictures.

## Your own voice

```ts
interface VoicePart { recording: string; place: 'before' | 'over'
  duration_s: number        // of the recording; a value from the client is ignored
  at_s: number              // over: where it starts, in the time of the source. before: 0
  word_edits: Record<string, string> }   // word of the recording -> corrected text; empty leaves it out
interface Recording { id: string; duration_s: number; words: { text: string; start: number; end: number }[]
  words_error: string | null   // why there are no words: an error code of a job, or voice_words_failed
  url: string }                // signed
```

| Route | Purpose |
|---|---|
| `GET /jobs/{id}/voice` → `Recording[]` | All recordings of a project, also those that no clip uses |
| `POST /jobs/{id}/voice` `{path}` → `201 Recording` | Copies an audio file, or the sound of a video, and writes down what is said. Answers when that is done, one at a time. `404 file_missing`, `422 no_audio`, `unreadable_media`, `voice_too_long` (over 2 minutes), `voice_silent`, `cannot_read`, `507 disk_full`, `404 media_missing` when the project was deleted meanwhile; nothing is kept then. `503 voice_stopped` when the app closes |
| `POST /jobs/{id}/voice/upload` (multipart `file`) | The same for what was recorded in the app |
| `POST /jobs/{id}/voice/{recording}/transcribe` → `Recording` | Tries again after a `words_error`. Gives a new recording to put in the place of the old one, so an earlier export without its captions no longer matches. `404 media_missing` |
| `/media/voice/{job}/{recording}` | Signed. WAV, supports ranges |

A clip uses a recording once it is in `voice.parts` of `PATCH /clips/{id}`. That answers `422 voice_missing` for a recording that is not of this project. Removing it there keeps the file, for undo.

How they are heard, in the preview and in the export, in the time of the finished clip:

- The first part with `before` starts at 0. Everything else moves up by its length: **from source to clip** adds it, and `duration_s` counts it. The first picture of the clip stays on the screen meanwhile.
- A part with `over` counts when `start_s <= at_s < end_s`. In the order of `at_s`, each starts at the latest of: the end of the introduction, the end of the comment before it, and the earliest of its own moment and the length of the clip minus its own length. What goes on after the clip is cut.
- During a comment the clip has 0.126 of its volume. In the 0.25 seconds before and after, the volume goes there and back in a straight line. Between two comments the lowest of both counts.
- Words of the clip whose middle is within a recording have no caption. A word that reaches into one ends there, or starts after it.
- The export brings the clip to the chosen loudness first, mixes the voice in at the same loudness, and then measures and corrects the whole.
- The code is in `backend/trendknip/pipeline/voice.py` and `frontend/src/features/editor/voice/layout.ts`. `backend/tests/data/voice.json` holds both to the same answers.

## Videos from a prompt

```ts
interface Plan { subject: string            // the prompt without what is said below
  count: number                            // 1..10. One when the prompt names no number
  seconds: number                          // 15..90, per video
  language: 'en' | 'nl'
  different: boolean                       // every video a story of its own. Always true for more than one
  tone: '' | 'funny' | 'scary' | 'exciting' | 'sad' | 'calm'   // when the prompt says so
  story: string | null                     // a text in the prompt that has to be used as it is, such as "use this story: ..."
  kind: 'story' | 'ad' | 'invitation' | 'announcement'; facts: Facts | null   // see create/facts.py
  style: '' | 'realistic' | 'drawn'        // '': the prompt does not say, so `pictures` decides
  said: ('count' | 'seconds' | 'language')[] }   // which of these the prompt named; the rest is a default

interface CreationOptions {
  voice: { kind: 'computer'; id: string; speed: number }   // id: see Voices, empty: the one that fits the prompt. speed: 0.8..1.3
       | { kind: 'own' }                   // the user records or chooses a file per video
  pictures: string[]                       // sources that may be used, the most wanted first. see `Plan.style` for which of them count
  sound: 'none' | 'soft'                   // soft: quiet sound under the voice, made by the app
  look: Look | null                        // null: the app chooses, another one for every video
  characters: Character[]                  // 0..4, the main character first. Empty: the app chooses
  inspirations: string[] }                 // what the look was made from, see "Looks"

type CreationStatus = 'working' | 'done' | 'cancelled'
interface Creation { id: string; prompt: string; plan: Plan; options: CreationOptions; status: CreationStatus
  job_id: string | null                    // the project, from the first finished video on
  created_at: string; videos: CreationVideo[] }

interface CreationVideo { id: string; position: number            // from 1
  status: 'waiting' | 'working' | 'needs_voice' | 'done' | 'failed' | 'cancelled'
  step: '' | 'download' | 'story' | 'voice' | 'pictures' | 'video'
  step_done: number; step_of: number       // for the words: scene 3 of 8. step_of 0: not known
  waits: boolean                           // for its turn, because other work is busy
  error_code: string | null
  preview: { url: string; start_s: number; end_s: number } | null   // signed: the file of the project and the part of this video.
                                           // Keeps the old part while the video is made again
  disclose: boolean                        // the answer for YouTube about altered or synthetic content: a picture of it is synthetic
  outdated: boolean                        // changed since it was made. POST .../make makes it again
  story: Story | null; clip_id: string | null }

interface Story { title: string; description: string; hashtags: string[]
  hero: string; place: string; ending: string    // what the app compares the videos by; ending is a spoiler
  to_check: boolean                        // tips, facts, or history: the user has to check it
  scenes: Scene[] }
interface Scene { id: string; text: string        // what is said, 1..300 characters
  wish: string                             // what the picture should show, in English, 0..300
  title: string                            // clean text over the picture, at most two lines: the name in an ad, 0..120
  shows: Shows | null                      // what the app draws. null: it follows from the text
  picture: Picture | null; start_s: number | null; end_s: number | null }   // in the finished video
interface Shows { place: string; things: { kind: string; colour: string | null; word: string }[]   // at most two; word: on a sign
  who: 'nobody' | 'one' | 'two' | 'group'; action: string   // one: the main character
  time: 'day' | 'evening' | 'night' | null; shot: 'wide' | 'close' | 'behind' | 'low' | null }   // the lists are in create/shows.py
interface Picture { source: string; ref: string   // ref: what the source itself knows it by
  kind: 'image' | 'video'; from_s: number  // video: where the used part starts
  credit: string                           // maker and link, when the terms of the source ask for it
  synthetic: boolean                       // made by an AI, in videos of older versions
  chosen: boolean                          // by the user, so it is not replaced when the story changes
  thumbnail_url: string | null }           // signed

interface CreateChoices {
  writer: { provider: string; model: string; server: string | null; ready: boolean; error_code: string | null; notice: boolean }
  pictures: { id: string; ready: boolean; error_code: string | null; needs_key: boolean; online: boolean }[] }
```

| Route | Purpose |
|---|---|
| `GET /create/choices` → `CreateChoices` | What can be used on this computer |
| `POST /create/understand` `{prompt}` → `Plan & { stories: number; longest_s: number \| null; missing: ('name' \| 'what' \| 'when')[]; voice: { id; name; varied: boolean } }` | By rules, without an AI and at once. `stories`: how many different ones the app can tell without an AI. `longest_s`: how long those can last at most, about; null when an AI writes them. `voice`: the recommended one. `varied`: the other videos of the prompt get other ones. `missing`: what an ad or invitation still needs; `POST /create` then gives `422 ad_needs_name`, `ad_needs_what`, or `ad_needs_when`. For showing it while the user types |
| `POST /create` `{prompt, plan?, options?, stories?: string[], confirm_download?, accept_terms?}` → `201 Creation` | Starts. `plan` can hold a part: what is left out is read from the prompt. `options` left out: `settings.create`. A voice that is still coming is waited for. `confirm_download` and `accept_terms`: the yes to `409 voice_download_required` and `409 voice_terms_required`, see Voices. `stories`: texts of the user, one per video, used as they are; then no AI is needed and `count` follows. `422 prompt_empty`, `422 prompt_unsuitable`, `409 ai_notice_required` `{provider, server}`, `409 ai_model_missing`, `409 writer_missing` (no AI is chosen, and there are no `stories`), `409 pictures_missing` (`plan.style` is `realistic` and no source of real pictures is ready; nothing was made), `507 disk_full` |
| `GET /create` → `Creation[]`, `GET /create/{id}` | The newest 20, newest first. Poll once a second while the status is `working` |
| `POST /create/{id}/cancel`, `POST /create/{id}/resume` | What is finished stays |
| `POST /create/{id}/videos/{video}/cancel` → `Creation` | Stops one video, the others go on. `.../make` starts it again |
| `DELETE /create/{id}` | Also its files. The project stays |
| `POST /create/{id}/videos` → `Creation` | One more video on the same prompt |
| `PATCH /create/{id}/videos/{video}` `{title?, description?, hashtags?, scenes?}` | `scenes` replaces the list: `{id?, text, wish, title?, shows?}[]`, 1 to 20. Without `title` it stays what it was. A new text without a new `wish` or `shows` clears both, so the picture follows the text. A scene that keeps its id and text keeps its voice, and with the same `wish` its picture. The title, description, and hashtags also go to the clip, unless the user changed them there. `409 busy` while this video is being made |
| `POST /create/{id}/videos/{video}/rewrite` `{wish?}` | Another story. `wish`: what has to be different |
| `POST /create/{id}/videos/{video}/make` | Makes it (again) with what it has now. Also after `failed` |
| `POST /create/{id}/videos/{video}/voice` `{path}`, `.../voice/upload` (multipart `file`) | The user's own voice for a video, see "Your own voice". The errors are the same |
| `GET /create/footage` → `{id, filename, duration_s, size_bytes, missing}[]` | The user's own footage, for the source `own`. `missing`: the file is not where it was |
| `POST /create/footage` `{path}` → `201` | Uses a file where it is, without copying it. `404 file_missing`, `422 unsupported_format`, `unreadable_media`, `no_picture`, `footage_too_short` (under 3 seconds), `too_much_footage` (200 files) |
| `POST /create/footage/upload` (multipart `file`) → `201` | The same for a browser, which has no paths. The app keeps this copy. Also `507 disk_full` |
| `DELETE /create/footage/{id}` | Forgets it. The file of the user stays |
| `POST /create/{id}/videos/{video}/scenes/{scene}/picture` `{source, ref, from_s?}` or `{source}` or `{}` | Chooses a picture, asks a source for another one, or lets the app pick again. `404 picture_missing`, `409 picture_source_missing` |

Error codes of a video: `story_too_alike`, `story_unusable`, `story_unsuitable` (after three attempts), the `ai_` codes of a job, `voice_model_missing`, `model_download_failed`, `voice_failed`, `create_failed` (drawing or joining went wrong), `picture_failed`, `picture_missing`, `pictures_missing` (no source of real pictures is ready), `picture_none` (none of them had anything for any scene), `stock_no_key` (a stock site without its key), `ffmpeg_failed`, `disk_full`, `internal`.

### Voices

| Route | Purpose |
|---|---|
| `GET /create/voices?language=` → `Voice[]` | Every voice for that language, also of a set that is not there. Those of the system last |
| `GET /create/voice-sets` → `VoiceSets` | Which sets are there and how far the others are. The app gets them by itself, see `create/voices/fetching.py` |
| `POST /create/voice-sets` `{ids: string[]}` → `202 VoiceSets` | The user wants these sets, also when they deleted them. `POST /models/{id}/download` does the same. `DELETE /models/{id}` keeps a set away from then on |
| `POST /create/voice-sets/first` `{ids}` → `202 VoiceSets` | The user looks at a voice of this set, so it goes before the others. A set that is `away` stays away |
| `POST /create/voice-sets/terms` `{ids}` → `VoiceSets` | The user saw the rules of these sets and agrees |
| `POST /create/{id}/videos/{video}/speak` `{voice: {id, speed}, all?, confirm_download?, accept_terms?}` → `Creation` | The same story, word for word, in another voice; `all`: every video that has a story. No AI and no source of pictures is asked |
| `POST /create/{id}/videos/{video}/speak/undo` → `Creation` | Back to the voice before, which was kept |
| `GET /create/{id}/videos/{video}/readings` → `{ ready: string[] }` | Voices that have read the whole story as it is now. The app lets them do that in the background |
| `POST /create/{id}/videos/{video}/sample` `{voice_id}` → sound | The whole story for a voice that is ready. Otherwise the first sentence, and the rest is then read before anything else. `409 voice_model_missing`, `409 voice_terms_required` |
| `GET /create?job_id=` | The creation that made a project, or an empty list |

```ts
interface Voice { id: string; source: 'kitten' | 'supertonic' | 'pokka' | 'system'; name: string
  language: 'en' | 'nl'; gender: 'f' | 'm' | ''; accent: string; styles: string[]
  sample_url: string }                                 // comes with the app, except for the system
interface VoiceSets { automatic: boolean; sets: VoiceSet[] }  // automatic: settings.create.auto_voices
interface VoiceSet { id: string; model_id: string; size_bytes: number; progress: number
  state: 'ready' | 'coming' | 'queued' | 'retrying' | 'no_space' | 'away'
  // retrying: after an error, by itself. away: deleted, or the app may not get it by itself
  needed_bytes: number | null; free_bytes: number | null   // with no_space
  needs_terms: boolean; accepted: boolean }            // its licence has rules for users
// A video has: voice: { id; name; source } | null (null: a recording of the user),
// recommended_voice: string, and can_undo_voice: boolean
// The source can also be one that is gone, in a video of an older version
```

Codes: `voice_missing`, `voice_model_missing`, `voice_failed`, `video_busy`, and from everything that needs a voice: `409 voice_download_required` `{sets: string[]}` when its set is `away`: show the size, call `POST /create/voice-sets`, and ask again; `409 voice_terms_required` `{sets}` before the first use of a set with rules: show them, call `.../terms`, and ask again.

`settings.create` = `{ voices: { en: string | null; nl: string | null }, speed: number, favourite_voices: string[], auto_voices: boolean, voice_sets: string[], deleted_voice_sets: string[], voice_terms: string[], own_voice: boolean, pictures: string[], sound: 'none' | 'soft' }`: what a new creation uses when the user chooses nothing else. A voice that is null is the recommended one. `voice_sets`: those that the user asked for. `deleted_voice_sets`: stay away. `voice_terms`: whose rules were accepted.

The length: `seconds` is that of the finished video. It is measured on the voice. More than 15% off is put right by speaking a little faster or slower, and otherwise by writing the story again.

The clips have the status `kept`, so `POST /jobs/{id}/export` exports all of them. `GET /health` names the work `create`.

The project of a creation is a normal source and job. `Source.type` and `Rights.basis` are `made`, and the job has `provider: 'made'` and `status: 'done'`. `GET /clips/{id}/words` gives no words outside the video of the clip, and trimming goes no further than that. A video that is made again is added to the end of the file: the clip keeps its id and style, and loses corrections of words, kept pauses, and its trim.

A source can deliver a file that is not of the app: the original of the user, or a shared copy. The app only reads it. When it has moved or was changed later, the finished video stays as it is. Only making that scene again needs it: then the scene gets another picture, or, when the user had chosen it, the video fails with `picture_missing`.

**The sources**

| `id` | What it is | `error_code` when it is not ready |
|---|---|---|
| `drawn` | Drawn by the app. Always works | |
| `own` | Another part of the user's own footage for every scene. Parts that were in no video yet go first, and no part comes twice in one creation | `footage_missing` |
| `pexels`, `pixabay` | Free videos, with the user's own key (`pexels_api_key`, `pixabay_api_key` in the settings). At most five words of `Scene.wish` go there, without brands | `stock_no_key`, `keyring_unavailable` |

**Realistic or drawn.** `Plan.style` decides, whatever `settings.create.pictures` says. Only a `plan.style` in `POST /create` overrules the prompt. `drawn`: `own` when it is in `options.pictures`, then `drawn`. `realistic`: the ready sources of `options.pictures` without `drawn`, and when none is left, `pexels` and `pixabay` when they have a key. Nothing is drawn then: a scene for which nothing is found is searched for in other words, then gets something from the search of a scene close by, and then `Picture.source` is `card`: the words in the colours of the video, with `Picture.error_code` `picture_none`. A video of only cards is not made. `''`: `options.pictures` in order, then `drawn`.

They can also stop with `stock_key_invalid` and `stock_limit` (no searches left for now), `offline`, `picture_missing`, `picture_failed`, and `disk_full`.

**Sources of pictures** are classes in `backend/trendknip/create/pictures/`, see `base.py` there: `id`, `state()`, `find(wish, used)`, `fetch(picture, folder)`. The core asks the sources of `options.pictures` as said above. It places what it gets in 1080 × 1920 with slow movement for a still, and puts `Scene.title` over it.

## Looks, characters, and inspiration

A look says how the videos of a creation look, in words and colours that the drawn scenes can use. It holds no picture and no text of the example it was made from. The shapes are in `backend/trendknip/create/look.py` and `frontend/src/api/look.ts`.

```ts
type Colour = string                       // "#rrggbb", small letters
interface Look { id: string; name: string
  palette: { sky: Colour; horizon: Colour  // high up, and near the horizon. Indoors the walls
             ground: Colour; light: Colour // light: the sun, lamps, windows
             accents: Colour[] }           // 1..6, for clothes, roofs, blocks, and signs, the most important first
  light: 'day' | 'evening' | 'night'; weather: 'clear' | 'rain' | 'snow'
  mood: 'calm' | 'happy' | 'tense' | 'sad' | 'mysterious' | 'exciting'
  places: ('course' | 'town' | 'street' | 'forest' | 'hills' | 'room' | 'corridor' | 'sea' | 'space')[]   // 0..4, the best first
  camera: { height: 'low' | 'normal' | 'high'; distance: 'near' | 'normal' | 'far'; pace: number }        // pace: 0.6..1.6
  shot_s: number | null                    // 1..15, how long a picture stays. null: as the story needs it
  captions: 'top' | 'middle' | 'bottom' | null   // null: as in the settings
  tone: 'funny' | 'scary' | 'warm' | 'epic' | 'calm' | 'factual' | null          // for the AI that writes
  words: string }                          // the look in one English sentence, for an AI that makes pictures
interface Character { id: string; name: string   // name: what the user calls it, never read from an example
  skin: Colour; head: 'none' | 'short' | 'long' | 'curly' | 'ponytail' | 'cap' | 'beanie' | 'hood'; hair_colour: Colour
  face: 'plain' | 'smile' | 'glasses' | 'freckles'
  jacket: Colour; trousers: Colour; shoes: Colour; bag: Colour | null
  size: number }                           // 0.8..1.15
interface Inspiration { id: string; kind: 'link' | 'video' | 'picture' | 'text'; name: string; url: string | null
  status: 'reading' | 'ready' | 'failed'; error_code: string | null
  limited: boolean                         // of a link only the preview of the page was used, and of a YouTube video nothing
  seen_by_ai: boolean                      // an AI that can see looked at it as well
  thumbnails: string[]                     // signed: small copies of what was looked at
  embed_url: string | null }               // signed: the official player, for a video of YouTube
```

| Route | Purpose |
|---|---|
| `POST /create/inspiration` `{url}`, `{path}`, or `{text}` → `201 Inspiration` | Starts reading an example. Several at once are several calls. Poll while the status is `reading`. `409 ai_notice_required` `{provider, server, about: 'pictures'}`: pictures would go to a server for which the user agreed to text only; send `{pictures_to_ai: false}` to go on without that. An AI that cannot see is not asked at all |
| `POST /create/inspiration/upload?pictures_to_ai=` (multipart `file`) → `201 Inspiration` | The same for a dropped or pasted file |
| `GET /create/inspiration/{id}`, `DELETE /create/inspiration/{id}` | One that no creation uses is removed after a day |
| `POST /create/look` `{inspirations: string[]}` → `{look: Look, characters: Character[]}` | One look from several examples. Nothing is saved |
| `POST /create/figure` `Character` → PNG with a clear background | For the live figure in the editor, drawn by the code that draws the videos |
| `GET, POST /create/looks`, `PUT, DELETE /create/looks/{id}` | "My looks" |
| `GET, POST /create/characters`, `PUT, DELETE /create/characters/{id}` | "My characters" |

A YouTube link of somebody else is `ready` at once, with `limited: true` and no thumbnails: ask for a screenshot or a recording. A link to a video that is in the app with a choice of rights is read completely.

Errors of the two `POST` routes: `404 file_missing`, `422 bad_link`, `unsupported_example`, `unreadable_text`, `507 disk_full`. `POST /create/look`: `409 not_ready` while one is still being read. An example that `failed` has one of `unreadable_media`, `unreadable_picture`, `picture_too_large` (over 40 MB or 50 million pixels), `no_picture` (sound only), `unreadable_text`, `link_no_preview` (the page offers nothing), `link_not_supported`, `bad_link`, `site_refused`, `video_unavailable`, `site_unreachable`, or `internal`. `422 too_many_saved`: at most 200 looks and 200 characters.

Agreeing to pictures: add the `server` of the `409` to `general.ai_pictures_accepted` in the settings.

`POST /create` takes the look, characters, and inspirations in `options`. They are copied, so changing "my look" later changes no video.

## Footage from the user's own graphics card

```ts
interface Generation { id: string; style_id: string; prompt: string
  ratio: '9:16' | '16:9' | '1:1'; seconds: number /* 2 to 5 */; quality: 'draft' | 'full'
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled'
  stage: 'thinking' | 'sending' | 'waiting' | 'working' | 'silent' | 'fetching' | null  // null: waits for its turn here
  error_code: string | null; created_at: string; started_at: string | null; finished_at: string | null
  job_id: string | null                  // the project, once it is done
  thumbnail_url: string | null }         // signed
interface VideoStyle { id: string; fixed: boolean
  name: string | null; idea: string | null  // null for the fixed ones: animation, blocks, nineties, modern
  look: string                           // what the model is told. Empty: the AI still has to answer
  written_by: 'ai' | 'user' | 'failed' | null  // failed: no usable answer, so the words of the user
  pictures: string[]                     // signed. Made by the user's own model. Empty: show the examples of the app
  work: Generation | null }              // pictures that are being made, or that failed
```

| Route | Purpose |
|---|---|
| `GET /generate` → `Generation[]` | The videos, the newest first. Not the pictures of styles |
| `POST /generate` `{style_id, prompt, ratio?, seconds?, quality?}` → `201 Generation` | `409 comfyui_not_set`, `404 not_found` for the style, `409 generation_changed` while the AI still writes the style |
| `POST /generate/{id}/cancel`, `POST /generate/{id}/retry`, `DELETE /generate/{id}` | `204`. `409 generation_changed` when it is not in a state for that. Only one that failed or was cancelled can be removed: a finished one goes away with its project. Also for the `work` of a style |
| `POST /generate/test` → `{ok, code, version, device, missing: string[]}` | `code` is `ok` or one of the codes below. With `comfyui_files_missing`, `missing` has the names |
| `GET /generate/styles` → `VideoStyle[]` | The fixed ones first |
| `POST /generate/styles` `{idea, use_ai}` → `201 VideoStyle` | Also starts making its pictures. `409 comfyui_not_set`, `409 style_ai_not_ready` when there is no AI, or its server is not in `general.ai_notice_accepted` |
| `PATCH /generate/styles/{id}` `{name?, look?}` → `VideoStyle`, `DELETE /generate/styles/{id}` → `204` | Only for styles of the user; `404` for a fixed one. `409 generation_changed` while it is being written, or, for deleting, while its pictures are being made |
| `POST /generate/styles/{id}/pictures` → `201 VideoStyle` | New pictures, also for a fixed style. The old ones stay until these are there. `409 generation_changed` when they are already being made |
| `DELETE /generate/styles/{id}/pictures` → `204` | Back to the examples of the app |
| `/media/style/{id}/{name}` | Signed. JPEG |

Error codes: `comfyui_unreachable`, `comfyui_odd` (something else answers there), `comfyui_too_old`, `comfyui_files_missing`, `comfyui_refused`, `comfyui_memory` (too little on the graphics card), `comfyui_failed`, `comfyui_lost` (ComfyUI was started again), `comfyui_stopped` (somebody cancelled it there), `comfyui_no_video`, `disk_full`, `internal`.

A finished video is a source with a job that is `done`. The `provider` of that job and its only clip is `generated`. Its transcript has no words, and its clip runs from `start_word` 0 to `end_word` -1, so changing those gives `422 bad_range`. It has no score.
