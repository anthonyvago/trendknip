import type { VideoDetails } from '../../api/discover'
import { createLinkSource, type LinkVideo } from '../../api/links'
import type { Source } from '../../api/projects'
import { createVideoSource, type RightsChoice } from '../../api/rights'

export const IMPORT_SETTINGS = '/settings/imports'

/** For the address of a video: the user already asked for clips, so go to the question. */
export const MAKE_CLIPS = { makeClips: true }

/** A video on the internet that becomes a source once the user has made the choice of rights. */
export interface NewVideo {
  /** Keeps what the user filled in for this video. */
  draftId: string
  site: string
  /** The credit for a Creative Commons video, or null without such a licence. */
  credit: string | null
  /** Clips have to be shared under the same licence. */
  shareAlike: boolean
  /** The channel the user marked as their own, when the video is from there. */
  ownChannel?: string
  createSource: (choice: RightsChoice) => Promise<Source>
}

export const fromFeed = (video: VideoDetails, own: boolean): NewVideo => ({
  ownChannel: own ? video.channel_title : undefined,
  draftId: video.video_id,
  site: 'YouTube',
  credit: video.credit,
  // YouTube only offers CC BY.
  shareAlike: false,
  createSource: (choice) => createVideoSource(video.video_id, choice),
})

export const fromLink = (video: LinkVideo): NewVideo => ({
  draftId: video.url,
  site: video.site,
  credit: video.credit,
  shareAlike: video.license === 'CC BY-SA',
  createSource: (choice) => createLinkSource(video.link_id, choice),
})
