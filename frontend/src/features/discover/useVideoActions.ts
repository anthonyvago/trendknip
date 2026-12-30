import { useCallback, useState } from 'react'

import {
  useAddSource,
  useDeleteSource,
  useFeedSources,
  useHiddenChannels,
  useHideChannel,
  useMark,
  type FeedVideo,
  type Mark,
} from '../../api/discover'
import { useI18n } from '../../i18n'

export interface Notice {
  text?: string
  error?: unknown
}

// So that showing a hidden video again also brings its bookmark back.
const markBeforeHiding = new Map<string, Mark>()

/** What the user can do with a video and its channel, on a card and on the video's own screen. */
export function useVideoActions() {
  const { t } = useI18n()
  const [notice, setNotice] = useState<Notice | null>(null)
  const sources = useFeedSources().data
  const hiddenChannels = useHiddenChannels().data
  const mark = useMark().mutate
  const hideChannel = useHideChannel().mutate
  const follow = useAddSource().mutate
  const unfollow = useDeleteSource().mutate

  const onError = (error: unknown) => setNotice({ error })
  const say = (text: string) => ({ onError, onSuccess: () => setNotice({ text }) })
  const followed = (video: FeedVideo) =>
    sources?.find(
      ({ kind, params }) => kind === 'channel' && params.channel_id === video.channel_id,
    )

  return {
    notice,
    dismissNotice: useCallback(() => setNotice(null), []),
    isFollowed: (video: FeedVideo) => followed(video) !== undefined,
    isChannelHidden: (video: FeedVideo) =>
      hiddenChannels?.some(({ channel_id }) => channel_id === video.channel_id) ?? false,
    /** Without a bookmark the video is still seen, so it does not come back as new. */
    setSaved: (video: FeedVideo, saved: boolean) =>
      mark({ video, mark: saved ? 'saved' : 'seen' }, { onError }),
    hide: (video: FeedVideo) => {
      if (video.mark) markBeforeHiding.set(video.video_id, video.mark)
      mark({ video, mark: 'hidden' }, { onError })
    },
    showAgain: (video: FeedVideo) =>
      mark({ video, mark: markBeforeHiding.get(video.video_id) ?? 'seen' }, { onError }),
    toggleFollow: (video: FeedVideo) => {
      const channel = video.channel_title
      const source = followed(video)
      if (source) return unfollow(source.id, say(t('discover.unfollowed', { channel })))
      follow(
        { kind: 'channel', label: channel, params: { channel_id: video.channel_id } },
        say(t('discover.followed', { channel })),
      )
    },
    setChannelHidden: ({ channel_id, channel_title }: FeedVideo, hidden: boolean) =>
      hideChannel({ channel: { channel_id, channel_title }, hidden }, { onError }),
  }
}

export type VideoActions = ReturnType<typeof useVideoActions>
