import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Nothing was changed, because the keyring of your computer is not available. Unlock it and try again.',
  'error.address_changed':
    'The address changed in the meantime. Check which server the key is for and paste it again.',
  'error.address_missing': 'Fill in the address of the server first.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',

  // Discover
  'error.offline': 'You are offline. See whether your internet connection works and try again.',
  'error.quota_exceeded': 'Today’s searches are used up. You can update again tomorrow.',
  'error.key_missing': 'The list cannot update without a YouTube key.',
  'error.key_invalid': 'YouTube does not accept your key. Check the key or make a new one.',
  'error.api_not_enabled':
    'Your key is right, but the YouTube Data API is still off in Google Cloud. Turn it on and try again.',
  'error.youtube_error': 'YouTube does not give a usable answer right now. Try again later.',
  'error.chart_not_found':
    'YouTube has no list of popular videos for this country and category. Choose another combination.',
  'error.channel_not_found': 'This channel was not found. Check the link or the name with @.',
  'error.too_many_topics':
    'This many topics do not fit within the daily number of searches. Pause a topic or update less often.',
  'error.invalid_source': 'Enter a search term of one or more words.',
  'error.source_not_found': 'This item no longer exists. Open the screen again.',
  'error.video_not_found': 'This video is no longer in the feed. Refresh the feed and try again.',
  'error.bad_cursor': 'The list has changed in the meantime. Choose “All” to load it again.',
  'error.invalid_request':
    'The app could not process this. Check what you entered and try again.',
  'error.not_found': 'This no longer exists. Go back and choose again.',
  'error.cancelled': 'This was cancelled.',
  'error.already_added': 'This file is already in your projects.',
  'error.unsupported_format':
    'This kind of file does not work. Choose a video (mp4, mov, mkv, webm, m4v) or audio (mp3, wav, m4a).',
  'error.unreadable_media': 'This file cannot be read. It may be damaged. Try another file.',
  'error.no_audio':
    'This video has no sound. The app needs speech to find highlights. Choose a video with sound.',
  'error.bad_subtitles':
    'This subtitle file cannot be read. Choose another .srt file, or continue without one.',
  'error.not_ready': 'The video is still being prepared. Try again in a moment.',
  'error.bad_range': 'This clip cannot start or end here. Choose another word.',
  'error.unknown_style': 'This caption style no longer exists. Choose another style.',
  'error.folder_unavailable':
    'The export folder cannot be reached. Connect the drive, or choose another folder in Export options.',
  'error.no_speech':
    'No speech was found in this video. Check the sound, or choose a larger speech model in Settings.',
  'error.no_clips':
    'No strong moment was found, so there are no dull clips either. Try a video with a story, a question, or clear advice. In Settings you can choose an AI service or a shorter minimum length.',
  'error.model_missing':
    'This speech model no longer exists. Choose another model in Settings.',
  'error.model_download_failed':
    'The model could not be downloaded. Check your internet connection and try again.',
  'error.ai_notice_required':
    'The text of your video goes to an AI service. Read what that means in Settings, under Choosing highlights.',
  'error.cloud_model':
    'This model runs on the servers of Ollama, so the text of your video would leave your computer. Choose a model without cloud in its name.',
  'error.ai_no_key':
    'There is no key for this AI service yet. Add one in Settings, or choose Without AI.',
  'error.ai_bad_key':
    'The AI service does not accept your key. Check the key in Settings.',
  'error.ai_rate_limited':
    'Your limit or credit at the AI service is used up. Wait a moment, add credit, or choose another method.',
  'error.ai_unreachable':
    'The AI service cannot be reached. Check your internet connection and try again.',
  'error.ai_ollama_unreachable':
    'Ollama at {address} does not answer. Turn on that computer, start Ollama, and try again.',
  'error.ai_model_missing':
    'No AI model is chosen, or the chosen model no longer exists. Choose a model in Settings.',
  'error.ai_refused':
    'The AI service does not want to judge this video. Try another service or choose Without AI.',
  'error.ai_bad_answer':
    'The AI model gave no usable answer. Try again or choose another model.',
  'error.media_missing':
    'The video file cannot be found anymore. Add the video again.',
  'error.batch_disk_full':
    'There is not enough space for all these clips. Free up some space, or export them one by one.',
  'error.disk_full':
    'Your disk is full. Free up some space and try again.',
  'error.disk_full.space':
    'Not enough space on your disk. Needed: {needed}. Free: {free}. Free up some space and try again.',
  'error.batch_disk_full.space':
    'Not enough space for all these clips. Needed: {needed}. Free: {free}. Free up some space, or export them one by one.',
  'error.disk_full.storage': 'Look at storage',
  'error.create_failed':
    'The app could not put this video together. Your story is safe. Try again. If it keeps happening, make an error report.',
  'error.export_failed':
    'This clip could not be exported. Your video and your edits are safe. Try again. If it keeps happening, make an error report.',
  'error.ffmpeg_failed':
    'The video could not be processed. The file may be damaged. Try another file.',
  'error.internal':
    'Something went wrong in the app. Try again. If it keeps happening, make an error report.',
  'error.job_not_found':
    'This analysis no longer exists.',
  'error.job_not_active':
    'This analysis has already finished or stopped.',
  'error.job_active':
    'This analysis is still running. Wait until it is done, or stop it first.',
  'error.busy':
    'This is in use right now, by an analysis or an update. Wait a moment and try again.',
  'error.rights_required': 'First choose which right you have to use this video.',
  'error.file_required': 'This video has no file yet. Choose a file on your computer.',
  'error.confirm_large': 'This is a large video. Confirm that you want to get it.',
  'error.note_required': 'Describe how the maker gave permission.',
  'error.license_not_cc':
    'The website reports no Creative Commons licence for this video. Choose another right.',
  'error.file_present': 'This video already has a file.',
  'error.file_mismatch':
    'This file has a different length than the video your clips come from. Choose the original file.',
  'error.youtube_paused':
    'YouTube just refused a video. The app therefore does not ask for another one until {time}. Choose a file on your computer, or try again after that.',
  'error.youtube_refused': 'YouTube does not release this video. Choose a file on your computer.',
  'error.video_private': 'This is a private video. Choose a file on your computer.',
  'error.video_members_only':
    'This video is only for members of the channel. Choose a file on your computer.',
  'error.video_unavailable':
    'This video is not available. It may have been removed or blocked in your country. Choose a file on your computer.',
  'error.video_drm': 'This video is protected against copying. Choose a file on your computer.',
  'error.video_age_restricted':
    'This video has an age limit, so the app cannot get it. Choose a file on your computer.',
  'error.video_is_live':
    'This broadcast is still going or has yet to start. Try again when it is over, or choose a file.',
  'error.download_failed':
    'Getting the video did not work. Check your internet connection and try again, or choose a file.',
  'error.update_failed':
    'The update did not work. The version you had stays in use. Try again later.',
  'error.update_bad_hash': 'The download was damaged and is not installed. Try again.',
  'error.update_test_failed':
    'The new version does not work well on this computer. The version you had stays in use.',
  'error.no_previous_version': 'There is no previous version to go back to.',
  'error.video_paid':
    'This video needs a payment or YouTube Premium. Choose a file on your computer.',
  'error.video_content_warning':
    'YouTube asks for a confirmation first because of the content of this video. The app does not give it for you. Choose a file on your computer.',
  'error.crashed':
    'The app stopped twice during this analysis. Choose a smaller speech model or turn off the graphics card in Settings, and try again.',
  'error.ai_model_unusable':
    'Ollama cannot run this AI model. Often the computer with Ollama has too little memory. Choose a smaller model in Settings. The log of Ollama says more.',
  'error.ai_model_slow':
    'The AI model takes too long to answer. Choose a smaller model in Settings, or use Ollama on a faster computer.',
  'error.ai_ollama_settings':
    'Two settings of Ollama do not fit together. In Ollama, set OLLAMA_FLASH_ATTENTION to 1, start Ollama again, and then try again here.',
  'error.invalid_key':
    'This key has characters that do not belong in it. Copy the key again and paste it here.',
  'error.bad_address':
    'This address is not valid. It starts with https:// and holds no name or password.',
  'error.https_required':
    'This address starts with http, so your key would be readable on the internet. Use an address that starts with https.',
  'error.no_subscription':
    'Postiz knows your key, but your account has no subscription. Check this in Postiz.',
  'error.postiz_error': 'Postiz has a problem. Try again later.',
  'error.postiz_refused':
    'Postiz refuses this post. Check the text and the settings of the channel.',
  'error.plan_limit':
    'Your Postiz plan does not allow more posts this month. See in Postiz what you can do.',
  'error.rate_limited':
    'Postiz only takes a limited number of posts per hour. Try again later. Your video will not have to be uploaded again.',
  'error.platform_failed': 'The platform refused this post. Change it or try again.',
  'error.remote_missing': 'This post is no longer in Postiz. Try again to create it once more.',
  'error.interrupted': 'The app closed before this post was sent. You can safely try again.',
  'error.unknown_outcome':
    'We are not sure whether this post was made. Check Postiz or the platform before you post it again.',
  'error.not_failed': 'This post did not fail, so there is no need to try again.',
  'error.not_confirmed': 'First confirm that you want to post this now.',
  'error.forbidden_characters': 'YouTube does not allow the characters < and >. Remove them.',
  'error.file_too_large':
    'This video is larger than 1 GB, which Postiz does not accept. Make the clip shorter.',
  'error.duplicate':
    'This clip is already on its way to this channel, or the same post is already there.',
  'error.attribution_not_shown':
    'Your text is not shown here, so the attribution is not either. Choose another way to post.',
  'error.date_too_far': 'You can plan up to a year ahead. Choose an earlier date.',
  'error.export_changed':
    'The video you chose is gone, or the clip was changed since. Publish the clip again.',
  'error.already_published': 'This post is already online. Remove it on the platform itself.',
  'error.bad_theme':
    'This theme is not valid. Check the values.',
  'error.bad_style':
    'This caption style is not valid. Check the values.',
  'error.builtin':
    'This is part of the app and cannot be changed. Make a copy first.',
  'error.wrong_file_type':
    'This file does not have the right extension. Choose a TrendKnip file or keep the suggested extension.',
  'error.file_missing':
    'The file was not found. It may have been moved. Choose it again.',
  'error.cannot_read':
    'The file cannot be opened. Check that you have access to it.',
  'error.cannot_write':
    'Saving here does not work. Choose another folder or free up space.',
  'error.framing_failed':
    'The app stopped twice while it looked for faces in this clip. The frame is therefore in the centre. Choose a frame yourself if that is better.',
  'error.faces_unavailable':
    'The app cannot look for faces right now, so the frame is in the centre. Check your internet connection and open the clip again, or choose a frame yourself.',

  // Links
  'error.module_off':
    'Getting videos from the internet is off. Turn it on, or choose a file on your computer.',
  'error.bad_link':
    'This is not a link to a video on the internet. Copy the whole address from the browser. It starts with https://.',
  'error.link_not_supported':
    'The app cannot find a video on this page. Check the link, or choose a file on your computer.',
  'error.link_is_playlist':
    'This link belongs to a list or channel. Open one video and copy that link.',
  'error.link_busy':
    'Another link is already being looked up. Wait a moment and try again.',
  'error.site_unreachable':
    'This website cannot be reached. Check the link and your internet connection.',
  'error.license_changed':
    'The website now names another licence than when you looked up the link. Choose again which right you have.',
  'error.link_expired':
    'This was looked up too long ago. Choose “Use another link” and look up the video again.',
  'error.site_refused':
    'This website does not release the video. Choose a file on your computer.',
  'error.logo_not_png':
    'This is not a PNG file. Save your logo as PNG and choose it again.',
  'error.logo_too_large':
    'This file is too large. Choose a PNG of at most 10 MB and 25 million pixels.',
  'error.logo_damaged':
    'This PNG is damaged or incomplete. Save your logo again and try once more.',
  'error.microphone_denied':
    'TrendKnip may not use the microphone. Allow it in the privacy settings of your computer, under Microphone. You can also choose an audio file.',
  'error.microphone_missing': 'The app finds no microphone. Connect one, or choose an audio file.',
  'error.microphone_busy':
    'The microphone does not work. Another program may be using it. Close that and try again, or choose an audio file.',
  'error.microphone_failed': 'Recording does not work on this computer. Choose an audio file.',
  'error.voice_too_long': 'This is too long. A recording or audio file can be at most 2 minutes.',
  'error.voice_silent':
    'There is nothing to hear in this sound. Check that you use the right microphone.',
  'error.voice_missing':
    'A recording of your voice is gone. Remove it from the clip or record it again.',
  'error.voice_words_failed': 'Writing down what you said did not work.',
  'error.voice_stopped': 'This stopped because the app closed. Record it again.',

  // Videos from a prompt
  'error.story_too_alike':
    'This story stayed too much like one of the others. Try again, or write it yourself.',
  'error.story_unusable':
    'Three times the AI wrote something that cannot become a video. Try again, or choose another model.',
  'error.story_unsuitable':
    'The story was not suitable for everyone. Change your prompt a little and try again.',
  'error.prompt_empty':
    'First type what video you want.',
  'error.prompt_unsuitable':
    'The app does not make a video of this. Choose a subject that is suitable for children too, without real people.',
  'error.ad_needs_name':
    'What is it called? Add the name to your prompt between quotation marks, such as: for my company "Sweet Corner".',
  'error.ad_needs_what':
    'What does it do, and for whom? Add one line to your prompt, such as: we repair bikes at your home.',
  'error.ad_needs_when':
    'When is it? Add the day to your prompt, such as: on Saturday 6 June at 2 pm.',
  'error.writer_missing':
    'First choose an AI that writes the story, or write it yourself.',
  'error.voice_model_missing':
    'The voice is not on your computer yet. Try again, and the app downloads it.',
  'error.voice_failed':
    'Reading out the story did not work. Try again, or choose another voice.',
  'error.footage_missing': 'You have not added any videos yet, or they are no longer there.',
  'error.footage_too_short': 'This video is shorter than 3 seconds. Choose a longer one.',
  'error.too_much_footage': 'The list is full. Remove a video first.',
  'error.no_picture': 'This file only has sound. Choose a video.',
  'error.ai_image_no_key': 'This needs a key of OpenAI or Google, for which you pay per picture.',
  'error.ai_video_no_key': 'This needs a key for Google Gemini, for which you pay per second of video.',
  'error.pictures_missing':
    'There is no source of real pictures yet. Connect Pixabay, which is free, at Settings, Videos from a prompt, and try again. Or ask for a drawn video.',
  'error.picture_none': 'No real picture was found for this. Describe in a few English words what should be seen.',
  'error.ai_image_unverified': 'OpenAI wants to verify your account before it makes pictures. You do that on its website.',
  'error.picture_refused': 'The service does not want to make this picture. Change the description.',
  'error.voice_none':
    'This computer has no voice for this language. On Windows, add one in Settings under Time & language, Speech. On a Mac: System Settings, Accessibility, Read & Speak. Or choose your own voice and read the story yourself.',
  'error.story_too_long':
    'This text is too long for one video. Make it shorter, or spread it over more videos.',
  'error.story_missing':
    'There is no story yet. Wait for it, or write it yourself.',
  'error.cost_not_accepted':
    'This costs money and you have not agreed to that yet. Try again, and the app asks you first.',
  'error.too_many_videos':
    'At most ten videos fit together. Start a new prompt for more.',
  'error.stock_no_key':
    'Pexels or Pixabay needs a free key. Add it under Settings, Videos from a prompt.',
  'error.stock_key_invalid':
    'Pexels or Pixabay does not accept the key. Check it under Settings, Videos from a prompt.',
  'error.stock_limit':
    'Pexels or Pixabay gives no more videos for now. Try again in an hour, or choose another source.',
  'error.voice_real_person':
    'The app does not copy the voice of a real person. Describe how the voice sounds instead: age, accent, pace, and mood.',
  'error.voice_description_unsuitable':
    'The app does not make this voice. Describe one that is suitable for everyone.',
  'error.voice_description_length':
    'Describe the voice in one to three sentences, of 20 to 500 characters.',
  'error.voice_places_full':
    'Your plan at ElevenLabs has no place for another voice. Delete one you do not use, or take a larger plan there. The voices you heard stay here for 90 days.',
  'error.voice_no_key':
    'This voice needs your own key. Add it under Settings, Videos from a prompt.',
  'error.voice_key_invalid':
    'The service of this voice does not accept the key, or the key may not read out text. Check it in Settings.',
  'error.voice_limit':
    'Your credit or limit at the service of this voice is used up. Choose another voice, or try again later.',
  'error.voice_not_in_plan':
    'Your plan at the service of this voice does not include it. Choose another voice, or a larger plan at that service.',
  'error.voice_refused':
    'The service would not read out this text. Change the sentence, or choose another voice.',
  'error.voice_offline':
    'The service of this voice cannot be reached. Check your internet connection and try again.',
  'error.costs_money':
    'This voice costs money. Agree to the costs first.',
  'error.video_busy':
    'This video is being made. Wait until it is done.',
  'error.picture_failed':
    'The pictures did not work. Try again, or choose another source.',
  'error.picture_missing':
    'This picture is no longer there. Choose another one.',
  'error.picture_source_missing':
    'This source of pictures cannot be used now. Look in Settings, Videos from a prompt.',
  'error.unsupported_example':
    'This kind of file does not work as an example. Choose a video, a picture, or a text.',
  'error.unreadable_picture':
    'This picture cannot be read. Choose another one.',
  'error.picture_too_large':
    'This picture is too large. Choose one of at most 40 MB and 50 million pixels.',
  'error.unreadable_text':
    'This text cannot be read. Save it as plain text and try again.',
  'error.link_no_preview':
    'This page shows nothing the app can use. Make a screenshot and paste it here.',
  'error.too_many_saved':
    'There is no room left. You can save at most 200.',
}

export default errors
