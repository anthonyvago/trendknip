const publish = {
  'publish.nav': 'Publish',
  'publish.title': 'Publish',
  'publish.views': 'View',
  'publish.view.prepare': 'Prepare',
  'publish.view.calendar': 'Calendar',
  'publish.retry': 'Try again',
  'publish.back': 'Back',

  'publish.connect.title': 'Post automatically with Postiz (optional)',
  'publish.connect.text':
    'Postiz is a separate service that manages your channels, such as YouTube, TikTok, and Instagram. TrendKnip prepares your clips there, and you decide if and when they go online.',
  'publish.connect.action': 'Set up Postiz',
  'publish.file.title': 'Post it yourself',
  'publish.file.text':
    'Show the file, drag it to the website or app of your channel, and paste the texts.',
  'publish.file.none': 'Approve a clip in your projects first. You can then save it here.',
  'publish.file.projects': 'Go to your projects',

  'publish.clips.title': 'Clips',
  'publish.clips.help': 'Choose one or more approved clips.',
  'publish.clips.loading': 'Loading clips…',
  'publish.clips.none.title': 'No approved clips yet',
  'publish.clips.none.text':
    'Open a project and approve the clips you want to post. They will then be ready here.',
  'publish.clips.from': 'From {source}',
  'publish.clips.open': 'Open the project',
  'publish.clips.missing':
    '{count} chosen clips are not approved yet or no longer exist. Approve them in your project first.',
  'publish.clips.missing.one':
    'A chosen clip is not approved yet or no longer exists. Approve it in your project first.',
  'publish.clips.more': 'Choose other clips',
  'publish.clips.less': 'Show only chosen clips',
  'publish.export.none': 'Not exported yet.',
  'publish.export.changed': 'Changed since the export. The file is still the old version.',
  'publish.export.no_video':
    'The video of this clip is gone. Choose the file again in your project.',
  'publish.export.automatic': 'Exporting happens by itself when sending.',
  'publish.export.action': 'Export clip',
  'publish.export.action.label': 'Export clip: {title}',
  'publish.export.busy': 'Exporting…',
  'publish.export.show': 'Show file',
  'publish.export.show.label': 'Show file: {title}',
  'publish.player': 'Preview of {title}',
  'publish.player.preparing': 'The video is being prepared for playback.',
  'publish.player.help': 'Part of the video. Captions and framing are in the file.',
  'publish.player.file': 'This is the file that is published.',

  'publish.channels.title': 'Channels',
  'publish.channels.help': 'Choose where the clips go.',
  'publish.channels.loading': 'Getting channels from Postiz…',
  'publish.channels.refresh': 'Refresh channels',
  'publish.channels.none':
    'There are no channels in Postiz yet. Add one there, then refresh this list.',
  'publish.channels.reconnect': 'Needs to be reconnected. Do that in Postiz and refresh the list.',
  'publish.channels.disabled': 'This channel is turned off in Postiz.',
  'publish.channels.unsupported':
    'TrendKnip cannot post to {platform} yet. Save the clip as a file and post it yourself.',

  'publish.texts.title': 'Texts',
  'publish.texts.wait': 'Choose at least one clip and one channel. You then write the texts here.',
  'publish.texts.suggesting': 'Making a suggestion…',
  'publish.texts.no_suggestion':
    'A suggestion is not available right now. Write the text yourself or try again.',
  'publish.texts.shared': 'Text for all channels',
  'publish.texts.single': 'Text of the post',
  'publish.texts.name': 'Title',
  'publish.texts.name.help': 'For {channels}',
  'publish.texts.content': 'Text',
  'publish.texts.hashtags': 'Hashtags',
  'publish.texts.hashtags.help': 'Separate them with a space. They go below the text.',
  'publish.texts.hashtags.suggested': 'Suggested hashtags',
  'publish.texts.hashtags.add': 'Add {tag}',
  'publish.texts.per_channel': 'Per channel',
  'publish.texts.count': '{used} of {limit} characters',
  'publish.texts.uses_shared': 'Uses the text above',
  'publish.texts.adjusted': 'Its own text',
  'publish.texts.adjust': 'Adjust',
  'publish.texts.adjust.label': 'Adjust: text for {channel}',
  'publish.texts.unadjust': 'Use the shared text after all',
  'publish.texts.suggest': 'Fill in a suggestion for {platform}',
  'publish.texts.preview': 'How the text appears in the post',
  'publish.texts.empty': 'No text',

  'publish.others.title': 'Material from others',
  'publish.others.question': 'What do you add yourself?',
  'publish.others.why':
    'YouTube and Facebook give less reach to channels that mostly repost videos from others. Reused videos can also cost your whole channel its income. A clear contribution of your own helps, but is no guarantee.',
  'publish.others.planned': 'When you chose the video, you said: {adds}.',
  'publish.others.planned.use': 'Use this',
  'publish.others.help':
    'For example an explanation, criticism, or a reaction. Your answer is not part of the post.',
  'publish.others.applies': 'This is about: {clips}',

  'publish.credit.help': 'This always goes below your text, on every channel.',

  'publish.settings.title': 'Settings per channel',
  'publish.settings.help':
    'The safest choice is already selected. These apply to every clip on that channel.',
  'publish.youtube.type': 'Who can see the video?',
  'publish.youtube.type.private': 'Only you (private)',
  'publish.youtube.type.unlisted': 'Everyone with the link (unlisted)',
  'publish.youtube.type.public': 'Everyone (public)',
  'publish.instagram.type': 'Kind of post',
  'publish.instagram.type.post': 'Post',
  'publish.instagram.type.story': 'Story, visible for 24 hours',
  'publish.tiktok.method': 'How do you want to post?',
  'publish.tiktok.method.DIRECT_POST': 'Directly to your profile',
  'publish.tiktok.method.UPLOAD': 'To your TikTok app, finish it there',
  'publish.tiktok.method.help':
    'The video arrives in the TikTok app without your text. Finish the post there within 24 hours and choose who sees it.',
  'publish.tiktok.privacy': 'Who can see the video?',
  'publish.tiktok.privacy.SELF_ONLY': 'Only you',
  'publish.tiktok.privacy.MUTUAL_FOLLOW_FRIENDS': 'Friends',
  'publish.tiktok.privacy.FOLLOWER_OF_CREATOR': 'Your followers',
  'publish.tiktok.privacy.PUBLIC_TO_EVERYONE': 'Everyone',
  'publish.tiktok.allow': 'Others may',
  'publish.tiktok.comment': 'Comment',
  'publish.tiktok.duet': 'Make a duet',
  'publish.tiktok.stitch': 'Make a stitch',
  'publish.tiktok.disclose': 'Advertising',
  'publish.tiktok.brand_organic': 'This advertises yourself or your own business',
  'publish.tiktok.brand_content': 'This is a paid partnership with another brand',
  'publish.tiktok.own_app':
    'Does Postiz use its own TikTok app that TikTok has not approved yet? Then your posts are only visible privately, whatever you choose here. At most 5 users can then post per 24 hours, with accounts set to private.',
  'publish.tiktok.own_app.self_hosted':
    'You use your own Postiz server, so this probably applies to you.',

  'publish.audience.followers': 'Visible on your profile',
  'publish.audience.story': 'Story, visible for 24 hours',
  'publish.audience.account': 'Visible on your page or profile',
  'publish.audience.tiktok_inbox': 'Only in your TikTok app, until you finish it yourself',

  'publish.plan.title': 'What will happen',
  'publish.plan.mode': 'Way of posting',
  'publish.mode.draft': 'Draft',
  'publish.mode.draft.help': 'Appears in Postiz. Nothing goes online.',
  'publish.mode.schedule': 'Schedule',
  'publish.mode.schedule.help': 'Goes online by itself at the moment you choose.',
  'publish.mode.now': 'Post now',
  'publish.mode.now.help': 'Goes online right away, after one last question.',
  'publish.plan.day': 'Date',
  'publish.plan.time': 'Time',
  'publish.plan.zone': 'In your time zone: {zone}',
  'publish.plan.when': 'Online on {moment}',
  'publish.plan.where': 'To these channels',
  'publish.plan.empty': 'Choose clips and channels. You then see here what will happen.',
  'publish.plan.computer':
    'TrendKnip does not have to be open at that moment. Postiz publishes the posts.',
  'publish.plan.uploads':
    'The next step sends the clips to Postiz. Until then everything stays on your computer.',
  'publish.submit.draft': 'Prepare {count} drafts',
  'publish.submit.draft.one': 'Prepare draft',
  'publish.submit.schedule': 'Schedule {count} posts',
  'publish.submit.schedule.one': 'Schedule post',
  'publish.submit.now': 'Publish {count} posts now…',
  'publish.submit.now.one': 'Publish post now…',
  'publish.submit.busy': 'Checking…',
  'publish.confirm.title': 'Put online now?',
  'publish.confirm.text':
    'These posts go online right away. After that you can only remove them on the platform itself.',
  'publish.confirm.action': 'Publish {count} posts now',
  'publish.confirm.action.one': 'Publish post now',

  'publish.problems': '{count} things still need attention. Nothing has been sent.',
  'publish.problems.one': 'One thing still needs attention. Nothing has been sent.',
  'publish.problem.unknown': 'Something is not right here. Check this post.',
  'publish.problem.not_exported':
    'The video of this clip is gone. Choose the file again in your project. Your clips and texts are kept.',
  'publish.problem.clip_not_approved': 'Approve this clip in your project first.',
  'publish.problem.file_too_large':
    'The file is too large, at most {limit}. Make the clip shorter and export it again.',
  'publish.problem.rights_required':
    'You have not said yet whether you may use this video. Do that in the project first.',
  'publish.problem.attribution_required':
    'The credit is missing. Fill it in above, or with the rights in your project.',
  'publish.problem.own_contribution_required': 'Fill in what you add yourself.',
  'publish.problem.text_too_long': 'Too long for {channel}: at most {limit} characters.',
  'publish.problem.title_required': '{channel} needs a title.',
  'publish.problem.title_too_long': 'Too long for {channel}: at most {limit} characters.',
  'publish.problem.forbidden_characters':
    '{channel} does not accept the characters < and >. Remove them.',
  'publish.problem.date_in_past': 'This moment has passed. Choose a later time.',
  'publish.problem.date_required': 'Choose a date and a time.',
  'publish.problem.date_skipped':
    'This time does not exist, because the clock moves forward an hour. Choose another time.',
  'publish.problem.date_too_far': 'Choose a moment within a year.',
  'publish.problem.attribution_not_shown':
    'Your required attribution is not visible this way. Choose another option.',
  'publish.problem.channel_disabled': '{channel} cannot be used now. Check the channel in Postiz.',
  'publish.problem.channel_unsupported': 'TrendKnip cannot post to {channel} yet.',
  'publish.problem.duplicate':
    'This post is already prepared for {channel}. Look in the calendar. This prevents a duplicate.',
  'publish.problem.setting_required': 'Make one more choice in the settings of {channel}.',
  'publish.problem.export_changed':
    'The clip was changed or the file is gone.',

  'publish.results.title': 'Result',
  'publish.results.busy':
    'The posts are being sent to Postiz. Leave the app open. You can keep working.',
  'publish.results.sent':
    'Postiz accepted {count} posts and is publishing them now. It is not confirmed yet that they are online.',
  'publish.results.sent.one':
    'Postiz accepted the post and is publishing it now. It is not confirmed yet that it is online.',
  'publish.results.draft': 'Is a draft in Postiz. Nothing has been put online yet.',
  'publish.results.scheduled': 'Everything is ready in Postiz.',
  'publish.results.published': 'Everything is online.',
  'publish.results.failed': '{count} posts need your attention. The others are in Postiz.',
  'publish.results.failed.one': 'One post needs your attention. The others are in Postiz.',
  'publish.results.all_failed': 'It did not work, or it is unclear. See for each post what you can do.',
  'publish.results.calendar': 'View in the calendar',
  'publish.results.next': 'Prepare a new post',

  'publish.status.pending': 'In progress',
  'publish.status.uploaded': 'Making the post',
  'publish.status.draft': 'Draft',
  'publish.status.scheduled': 'Scheduled',
  'publish.status.sent': 'On its way',
  'publish.status.published': 'Published',
  'publish.status.failed': 'Failed',
  'publish.status.unknown_outcome': 'Unclear',
  'publish.post.progress': 'Working on {channel}',
  'publish.post.draft':
    'Is a draft in Postiz. Nothing has been put online. Open Postiz to finish, schedule, or publish it.',
  'publish.post.scheduled': 'Goes online on {moment}',
  'publish.post.sent':
    'Postiz accepted this post and is publishing it now. It is not confirmed yet that it is online. TrendKnip keeps looking for a few minutes.',
  'publish.post.published': 'Published on {moment}',
  'publish.post.open': 'Open post',
  'publish.post.open_postiz': 'Open Postiz',
  'publish.post.audience': 'Who sees it: {audience}',
  'publish.post.text': 'Text of the post',
  'publish.post.edit': 'Edit',
  'publish.post.edit.label': 'Edit: post on {channel}',
  'publish.post.open.failed': 'Opening does not work. Copy this address to your browser: {url}',
  'publish.post.retry.help':
    'TrendKnip continues with what has not worked yet and first checks whether the post is already in Postiz. If that is not certain, we ask you.',
  'publish.post.retry.from': 'This is possible again from {moment}.',
  'publish.post.details': 'Message from Postiz or the platform',
  'publish.post.delete': 'Delete',
  'publish.post.delete.label': 'Delete: post on {channel}',
  'publish.unknown.text':
    'It is not certain whether this post arrived, for example because the connection dropped. It may already be in Postiz or on {channel}. TrendKnip does not send it again by itself, because it could then appear twice.',
  'publish.unknown.choice': 'Look in Postiz and on {channel} first. Then choose what is right.',
  'publish.unknown.check': 'Ask for the status again',
  'publish.unknown.missing': 'It is not there, send again',
  'publish.unknown.there':
    'It is already there',
  'publish.unknown.found': 'Found in Postiz. TrendKnip now follows this post.',
  'publish.forget.title': 'Remove the post from this list?',
  'publish.forget.text':
    'TrendKnip cannot find this post in Postiz, so it cannot follow it. Removing it from this list changes nothing in Postiz or on {channel}. A planned post stays planned.',
  'publish.unknown.still':
    'Postiz gives no certainty yet. Right after sending, that can still change. Ask for the status again in two minutes.',
  'publish.risk.unknown.title':
    'Are you sure it is not there?',
  'publish.risk.unknown.text':
    'If the post is already in Postiz or on {channel} after all, it will be there twice.',
  'publish.risk.unknown.action':
    'It is not there',
  'publish.risk.missing.title':
    'Make the post again?',
  'publish.risk.missing.text':
    'This post was in Postiz, but is gone. Usually someone deleted it. If it was already online on {channel}, it will be there twice.',
  'publish.risk.missing.action':
    'Make it again',
  'publish.risk.late.text':
    'The planned moment has passed. The post therefore goes online on {channel} right away.',
  'publish.risk.now.text':
    'You wanted to publish this post right away earlier. If you continue, it goes online on {channel} now.',
  'publish.post.prepare_again': 'Prepare the clip again',
  'publish.post.show_other':
    'View the other post',
  'publish.delete.title': 'Delete this post?',
  'publish.edit.title': 'Edit post',
  'publish.edit.help': 'The clip and the channel stay the same. Your texts are below.',
  'publish.edit.cancel': 'Cancel',
  'publish.edit.note': 'The old post disappears from Postiz. This one takes its place.',
  'publish.edit.no_clip':
    'The clip of this post was deleted or is no longer approved, so you cannot edit the post. This was your text:',
  'publish.delete.waiting':
    'The post for {channel} disappears from TrendKnip and from Postiz. It will not be published.',
  'publish.delete.sent':
    'Postiz is publishing this post. It may still appear on {channel}. Check that there yourself.',
  'publish.delete.published':
    'The post only disappears from this calendar. It stays online on {channel}. Delete it there yourself if you want to.',
  'publish.delete.failed': 'The post for {channel} disappears from this list. Your clip is kept.',
  'publish.delete.local.help':
    'You can still remove the post from this list only. If it is planned in Postiz, it stays planned there and will go online on {channel}.',
  'publish.delete.local':
    'Remove from this list only',

  'publish.calendar.month': 'Month',
  'publish.calendar.week': 'Week',
  'publish.calendar.range': 'Period',
  'publish.calendar.previous': 'Previous period',
  'publish.calendar.next': 'Next period',
  'publish.calendar.today': 'Today',
  'publish.calendar.refresh': 'Refresh status',
  'publish.calendar.refreshing': 'Refreshing…',
  'publish.calendar.zone': 'Times in {zone}.',
  'publish.calendar.keys': 'Arrow keys choose a day, Page Up and Page Down another period.',
  'publish.calendar.day': '{day}, {count} posts',
  'publish.calendar.day.one': '{day}, 1 post',
  'publish.calendar.more': '{count} more',
  'publish.calendar.empty': 'No posts on this day.',
  'publish.calendar.empty.period': 'There is nothing in this period yet.',
  'publish.calendar.error': 'The status is not up to date. This is the last known status.',

  'publish.error.key_missing': 'The connection with Postiz has no key. Fill it in in the settings.',
  'publish.error.being_published':
    'Postiz is publishing this post now, so it can no longer be changed.',
  'publish.error.media_missing':
    'The video of this clip is gone. Choose the file again in your project.',
  'publish.error.key_invalid':
    'Postiz does not accept your key. Make a new one in Postiz and fill it in in the settings.',
  'publish.error.unreachable':
    'Postiz cannot be reached. Check your internet connection and try again.',
  'publish.error.bad_address':
    'There is no Postiz at the address in the settings. Check the address there.',
  'publish.error.date_in_past':
    'The chosen moment passed before the post was ready. Nothing has been published.',
  'publish.error.busy': 'This post is being sent right now. Wait until that is done.',
  'publish.error.internal':
    'Something went wrong in the app before the post was sent. Nothing has been published.',
  'publish.error.validation_failed': 'This post cannot be sent again like this.',

  'publish.view.results': 'Results',
  'publish.texts.titles': 'Or choose another title:',
  'publish.plan.dates': 'When',
  'publish.plan.no_date': 'No valid moment yet',
  'publish.plan.many':
    'Postiz only takes a limited number of posts per hour. What does not fit, you send later with Try again.',
  'publish.spread.title': 'Order and spreading',
  'publish.spread.help': 'Put the clips in order and choose how far apart they go online.',
  'publish.spread.how': 'Spread',
  'publish.spread.same': 'All at the same moment',
  'publish.spread.day': 'One per day, same time',
  'publish.spread.two_days': 'One every two days, same time',
  'publish.spread.weekdays': 'One per chosen weekday, same time',
  'publish.spread.days': 'On these days',
  'publish.spread.first':
    'Choose the date and time of the first clip under Schedule. The other dates follow from it.',
  'publish.spread.only_schedule': 'Choose Schedule to spread the clips over days.',
  'publish.spread.day_of': 'Date of {title}',
  'publish.spread.time_of': 'Time of {title}',
  'publish.spread.up': 'Earlier: {title}',
  'publish.spread.down': 'Later: {title}',
  'publish.series.toggle': 'This is a series',
  'publish.series.help':
    'Puts the number of the part after the title, or after the first line where there is no title.',
  'publish.series.default': 'Part {part} of {total}',
  'publish.series.text': 'Text for the part',
  'publish.series.text.help': 'On the first clip: {example}',
  'publish.related.title': 'Send viewers to your full video',
  'publish.related.text':
    'Is this clip from a video on your own channel? Open the Short in YouTube Studio under Content and choose your full video under Related video. Viewers then see a link in the Short. You need the advanced features of YouTube for this.',
  'publish.figures.clip': 'Clip',
  'publish.figures.views': 'Views',
  'publish.figures.engaged_views': 'Engaged views',
  'publish.figures.viewed_percent': '% viewed',
  'publish.figures.average_percent': 'Average % viewed',
  'publish.figures.by_hand': 'Uploaded yourself',
  'publish.figures.next': 'Fill in the next one without figures',
  'publish.figures.saved': 'Saved',
  'publish.figures.wrong': 'This does not look like a valid number: {names}',
  'publish.figures.where': 'Where do I find these figures?',
  'publish.figures.where.1':
    'Open YouTube Studio and choose Content, tab Shorts. Click the Short and choose Analytics.',
  'publish.figures.where.2':
    'Views is at the top. Engaged views only counts people who kept watching.',
  'publish.figures.where.3':
    'Look for the part about choosing to view. Take the percentage viewed, not the percentage swiped away. YouTube sometimes calls this "stayed to watch".',
  'publish.figures.where.4':
    'Under engagement you find the average percentage viewed. It can be over 100% when people play the Short more than once.',
  'publish.figures.studio': 'Open YouTube Studio',
  'publish.figures.local':
    'Fill in what you know, the rest can stay empty. Enter takes you to the next clip. These figures stay on your computer.',
  'publish.figures.none': 'No clips to keep track of yet',
  'publish.figures.none.text':
    'Clips that you exported, or published on YouTube through Postiz, appear here.',
  'publish.learn.title': 'What your own clips show',
  'publish.learn.wait':
    'Too little to say anything yet. The app compares for the first time at {enough} clips with a percentage, and then after every {step} more. There are {filled} now.',
  'publish.learn.caution':
    'This only compares your own clips on this channel, as they were when you exported them. It does not say what causes a difference. A percentage here is the middle value of a group.',
  'publish.learn.chance':
    'The app is strict: it only calls a big difference clear. Even if nothing makes a difference, about 2 of 100 channels with 100 clips will see one at some point, by our estimate. No clear difference does not mean that there is no difference.',
  'publish.learn.again':
    'The app compares again after every {step} clips, not after every clip. If you keep looking, chance shows you a difference sooner or later. You now have {filled} clips with a percentage.',
  'publish.learn.older':
    'Note: {group} are mostly the older ones. So the difference can also come from something else that changed since then, such as your channel or the app.',
  'publish.learn.too_few':
    'Too little to say. There are too few clips of one of the two kinds, or the app does not know it of enough clips.',
  'publish.learn.unclear': 'No clear difference ({first}% and {second}%).',
  'publish.learn.viewed_percent':
    '{group} were viewed instead of swiped away more often: {better}% against {worse}%.',
  'publish.learn.average_percent': '{group} were watched further: {better}% against {worse}%.',
  'publish.learn.question': 'Opening with a question',
  'publish.learn.question.first': 'Clips that open with a question',
  'publish.learn.question.second': 'Clips that do not open with a question',
  'publish.learn.opening': 'Strong opening according to the app',
  'publish.learn.opening.first': 'Clips without a warning about the opening',
  'publish.learn.opening.second': 'Clips with a warning about the opening',
  'publish.learn.text': 'Text on screen at the start',
  'publish.learn.text.first': 'Clips with text on screen',
  'publish.learn.text.second': 'Clips without text on screen',
  'publish.learn.pauses': 'Pauses cut out',
  'publish.learn.pauses.first': 'Clips with pauses cut out',
  'publish.learn.pauses.second': 'Clips that kept their pauses',
  'publish.learn.length': 'Length',
  'publish.learn.length.first': 'Clips shorter than {split} seconds',
  'publish.learn.length.second': 'Clips of {split} seconds or longer',
  'publish.learn.score': 'Score of the app',
  'publish.learn.score.first': 'Clips with a score below {split}',
  'publish.learn.score.second': 'Clips with a score of {split} or higher',
  'publish.learn.voice': 'Your own voice',
  'publish.learn.voice.first': 'Clips with your own voice',
  'publish.learn.voice.second': 'Clips without your own voice',
  'publish.view.hand': 'Post yourself',
  'publish.hand.platform': 'Texts for',
  'publish.hand.copy_title': 'Copy title',
  'publish.hand.copy_title.label': 'Copy title: {title}',
  'publish.hand.copy_text': 'Copy text and hashtags',
  'publish.hand.copy_text.label': 'Copy text and hashtags: {title}',
  'publish.hand.copied': 'Copied',
  'publish.hand.failed': 'Copying does not work. Open the text below and select it yourself.',
  'publish.hand.edit': 'View or change the texts',
  'publish.hand.text': 'Text, with credit and hashtags',
  'publish.hand.credit': 'The credit is gone. It is required: {credit}',
  'publish.hand.reset': 'Go back to the suggestion of the app',
  'publish.hand.posted': 'I have posted it',
  'publish.hand.posted.label': 'I have posted it: {title}',
  'publish.hand.posted.title': 'Posted on {platform}?',
  'publish.hand.posted.text':
    'The app only remembers this. The clip appears in your calendar, and a clip on YouTube also with its date under Results.',
  'publish.hand.posted.day': 'When did you post it?',
  'publish.hand.posted.wrong': 'Choose today or an earlier day.',
  'publish.hand.posted.save': 'Remember',
  'publish.hand.online': 'On {channel} since {day}',
  'publish.post.by_hand': 'Posted by you on {day}',
  'publish.post.changed':
    'You changed the clip after that. This post has the clip from before the change.',
  'publish.error.date_in_future': 'This moment still has to come. Choose today or an earlier day.',
}

export default publish
