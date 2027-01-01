/** Pages outside the app. The shell only opens sites listed in src-tauri/capabilities/main.json. */
export const LINKS = {
  youtubeTerms: 'https://www.youtube.com/t/terms',
  youtubeOriginal:
    'https://support.google.com/youtube/blog/470890423/prioritizing-original-content-on-shorts',
  youtubeAltered: 'https://support.google.com/youtube/answer/14328491',
  youtubeInauthentic: 'https://support.google.com/youtube/answer/1311392',
  googlePrivacy: 'https://policies.google.com/privacy',
  googleNewProject: 'https://console.cloud.google.com/projectcreate',
  googleYoutubeApi: 'https://console.cloud.google.com/apis/library/youtube.googleapis.com',
  googleCredentials: 'https://console.cloud.google.com/apis/credentials',
  anthropicKeys: 'https://platform.claude.com/settings/keys',
  openaiKeys: 'https://platform.openai.com/api-keys',
  elevenlabsKeys: 'https://elevenlabs.io/app/settings/api-keys',
  geminiKeys: 'https://aistudio.google.com/apikey',
  ollamaDownload: 'https://ollama.com/download',
  ollamaNetwork: 'https://docs.ollama.com/faq',
  ollamaModels: 'https://ollama.com/search',
  youtubeStudio: 'https://studio.youtube.com/',
  postiz: 'https://platform.postiz.com/settings',
  pexelsKey: 'https://www.pexels.com/api/',
  pixabayKey: 'https://pixabay.com/api/docs/',
} as const
