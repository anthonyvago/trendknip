import type { FeedVideo } from '../../api/discover'
import type { LinkVideo } from '../../api/links'
import { createLinkSource } from '../../api/links'
import type { Source } from '../../api/projects'
import { createVideoSource, type RightsChoice } from '../../api/rights'

/** A video on the internet that becomes a source once the user has made the choice of rights. */
export interface NewVideo {
  /** Keeps what the user filled in for this video. */
  draftId: string
  site: string
  title: string
  maker: string | null
  url: string
  creativeCommons: boolean
  createSource: (choice: RightsChoice) => Promise<Source>
}

export const fromFeed = (video: FeedVideo): NewVideo => ({
  draftId: video.video_id,
  site: 'YouTube',
  title: video.title,
  maker: video.channel_title,
  url: video.url,
  creativeCommons: video.license === 'creativeCommon',
  createSource: (choice) => createVideoSource(video.video_id, choice),
})

export const fromLink = (video: LinkVideo): NewVideo => ({
  draftId: video.url,
  site: video.site,
  title: video.title,
  maker: video.channel,
  url: video.url,
  creativeCommons: video.license === 'creativeCommon',
  createSource: (choice) => createLinkSource(video.link_id, choice),
})
