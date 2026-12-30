const publish = {
  'publish.nav': 'Publish',
  'publish.title': 'Publish',
  'publish.views': 'View',
  'publish.view.prepare': 'Prepare',
  'publish.view.calendar': 'Calendar',
  'publish.retry': 'Try again',
  'publish.back': 'Back',

  'publish.connect.title': 'Connect Postiz first',
  'publish.connect.text':
    'Postiz is a separate service that manages your channels, such as YouTube, TikTok, and Instagram. TrendKnip prepares your clips there, and you decide if and when they go online.',
  'publish.connect.action': 'Set up Postiz',
  'publish.file.title': 'Save as a file',
  'publish.file.text': 'This always works, also without Postiz. You then post the video yourself.',
  'publish.file.none': 'Approve a clip in your projects first. You can then save it here.',
  'publish.file.projects': 'Go to your projects',

  'publish.clips.title': 'Clips',
  'publish.clips.help': 'Choose one or more approved clips.',
  'publish.clips.loading': 'Loading clips…',
  'publish.clips.none.title': 'No approved clips yet',
  'publish.clips.none.text':
    'Open a project and approve the clips you want to post. They will then be ready here.',
  'publish.clips.from': 'From {source}',
  'publish.clips.missing':
    '{count} chosen clips are not approved yet or no longer exist. Approve them in your project first.',
  'publish.clips.missing.one':
    'A chosen clip is not approved yet or no longer exists. Approve it in your project first.',
  'publish.clips.more': 'Choose other clips',
  'publish.clips.less': 'Show only chosen clips',
  'publish.export.none': 'Not exported yet',
  'publish.export.action': 'Export clip',
  'publish.export.action.label': 'Export {title}',
  'publish.export.busy': 'Exporting…',
  'publish.export.show': 'Show file',
  'publish.export.show.label': 'Show the file of {title}',
  'publish.player': 'Preview of {title}',
  'publish.player.help': 'Part of the video. Captions and framing are in the file.',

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
  'publish.texts.adjust.label': 'Adjust the text for {channel}',
  'publish.texts.unadjust': 'Use the shared text after all',
  'publish.texts.suggest': 'Fill in a suggestion for {platform}',
  'publish.texts.preview': 'How the text appears in the post',
  'publish.texts.empty': 'No text',

  'publish.others.title': 'Material from others',
  'publish.others.question': 'What do you add yourself?',
  'publish.others.why':
    'YouTube and Facebook give less reach to channels that mostly repost videos from others. Reused videos can also cost your whole channel its income. A clear contribution of your own helps, but is no guarantee.',
  'publish.others.help':
    'For example an explanation, criticism, or a reaction. Your answer is not part of the post.',
  'publish.others.applies': 'This is about: {clips}',
  'publish.attribution': 'Attribution',
  'publish.attribution.cc':
    'Required for Creative Commons. This goes below your text, on every channel.',
  'publish.attribution.permission':
    'Fill in what you agreed with the maker. This goes below your text, on every channel.',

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
    'Finish the post in the TikTok app within 24 hours. You also choose there who sees it.',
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
  'publish.problem.not_exported': 'Export this clip first.',
  'publish.problem.clip_not_approved': 'Approve this clip in your project first.',
  'publish.problem.file_too_large':
    'The file is too large, at most {limit}. Make the clip shorter and export it again.',
  'publish.problem.rights_required':
    'You have not said yet whether you may use this video. Do that in the project first.',
  'publish.problem.attribution_required':
    'Attribution is required for Creative Commons. Name the maker and the license.',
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
  'publish.problem.channel_disabled': '{channel} cannot be used now. Check the channel in Postiz.',
  'publish.problem.channel_unsupported': 'TrendKnip cannot post to {channel} yet.',
  'publish.problem.duplicate':
    'This post is already prepared for {channel}. Look in the calendar. This prevents a duplicate.',
  'publish.problem.setting_required': 'Make one more choice in the settings of {channel}.',

  'publish.results.title': 'Result',
  'publish.results.busy':
    'The posts are being sent to Postiz. Leave the app open. You can keep working.',
  'publish.results.done': 'Everything worked.',
  'publish.results.failed': '{count} posts did not work. The other posts are fine.',
  'publish.results.failed.one': 'One post did not work. The other posts are fine.',
  'publish.results.all_failed': 'It did not work. See for each post what you can do.',
  'publish.results.calendar': 'View in the calendar',
  'publish.results.next': 'Prepare a new post',

  'publish.status.pending': 'Uploading',
  'publish.status.uploaded': 'Making the post',
  'publish.status.draft': 'Draft',
  'publish.status.scheduled': 'Scheduled',
  'publish.status.sent': 'On its way',
  'publish.status.published': 'Published',
  'publish.status.failed': 'Failed',
  'publish.status.unknown_outcome': 'Unclear',
  'publish.post.progress': 'Uploading for {channel}',
  'publish.post.draft': 'Is a draft in Postiz. Nothing has been put online.',
  'publish.post.scheduled': 'Goes online on {moment}',
  'publish.post.sent':
    'Postiz is publishing this now. Refresh the status in the calendar to see if it is online.',
  'publish.post.published': 'Published on {moment}',
  'publish.post.open': 'Open post',
  'publish.post.open.failed': 'Opening does not work. Copy this address to your browser: {url}',
  'publish.post.retry.help':
    'You will not get a duplicate post. TrendKnip only continues with what has not worked yet.',
  'publish.post.retry.from': 'This is possible again from {moment}.',
  'publish.post.details': 'Message from Postiz or the platform',
  'publish.post.delete': 'Delete',
  'publish.post.delete.label': 'Delete the post on {channel}',
  'publish.unknown.text':
    'The connection dropped while sending. The post may already be in Postiz or on {channel}. TrendKnip does not send it again by itself, because it could then appear twice.',
  'publish.unknown.choice': 'Look in Postiz and on {channel} first. Then choose what is right.',
  'publish.unknown.check': 'Ask for the status again',
  'publish.unknown.missing': 'It is not there, send again',
  'publish.unknown.there': 'It is already there, remove from this list',
  'publish.unknown.confirm.title': 'Are you sure it is not there?',
  'publish.unknown.confirm.text':
    'If the post is already in Postiz or on {channel} after all, it will be there twice.',
  'publish.unknown.confirm.action': 'Send again',
  'publish.delete.title': 'Delete this post?',
  'publish.delete.waiting':
    'The post for {channel} disappears from TrendKnip and from Postiz. It will not be published.',
  'publish.delete.sent':
    'Postiz is publishing this post. It may still appear on {channel}. Check that there yourself.',
  'publish.delete.published':
    'The post only disappears from this calendar. It stays online on {channel}. Delete it there yourself if you want to.',
  'publish.delete.failed': 'The post for {channel} disappears from this list. Your clip is kept.',
  'publish.delete.local.help':
    'You can also remove it only from TrendKnip. What is already in Postiz stays there and can still go online.',
  'publish.delete.local': 'Remove only from TrendKnip',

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
  'publish.error.key_invalid':
    'Postiz does not accept your key. Make a new one in Postiz and fill it in in the settings.',
  'publish.error.unreachable':
    'Postiz cannot be reached. Check your internet connection and try again.',
  'publish.error.bad_address':
    'There is no Postiz at the address in the settings. Check the address there.',
  'publish.error.https_required':
    'The address of your Postiz server must start with https, otherwise others could read your key. Change it in the settings.',
  'publish.error.no_subscription':
    'Your Postiz account has no subscription that works with TrendKnip. Check this in Postiz.',
  'publish.error.postiz_error': 'Postiz has a problem right now. Try again later.',
  'publish.error.rate_limited':
    'Postiz does not accept new posts for a while, because many were sent shortly after each other.',
  'publish.error.plan_limit':
    'You reached the maximum of your Postiz subscription. Delete posts in Postiz or change your subscription.',
  'publish.error.postiz_refused':
    'Postiz refused this post. Read the message below and prepare a new post if needed.',
  'publish.error.platform_failed':
    'The platform did not publish this post. Read the message below. Often you have to reconnect the channel in Postiz.',
  'publish.error.remote_missing': 'This post is no longer in Postiz. It was deleted there.',
  'publish.error.interrupted':
    'The app was closed before the post was sent. Nothing has been published.',
  'publish.error.date_in_past':
    'The chosen moment passed before the post was ready. Prepare a new post with a later time.',
  'publish.error.not_exported':
    'The file of this clip is gone. Export the clip again and try once more.',
  'publish.error.file_too_large':
    'The file is too large for Postiz. Make the clip shorter and prepare a new post.',
  'publish.error.busy': 'This post is being sent right now. Wait until that is done.',
  'publish.error.not_failed': 'This post already worked. Sending it again is not needed.',
  'publish.error.unknown_outcome':
    'It is not certain whether this post is already in Postiz. Look there first.',
}

export default publish
