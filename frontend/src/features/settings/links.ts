/** Pages outside the app. The shell only opens sites listed in src-tauri/capabilities/main.json. */
export const LINKS = {
  youtubeTerms: 'https://www.youtube.com/t/terms',
  youtubeOriginal:
    'https://support.google.com/youtube/blog/470890423/prioritizing-original-content-on-shorts',
  googlePrivacy: 'https://policies.google.com/privacy',
  googleNewProject: 'https://console.cloud.google.com/projectcreate',
  googleYoutubeApi: 'https://console.cloud.google.com/apis/library/youtube.googleapis.com',
  googleCredentials: 'https://console.cloud.google.com/apis/credentials',
  anthropicKeys: 'https://platform.claude.com/settings/keys',
  openaiKeys: 'https://platform.openai.com/api-keys',
  geminiKeys: 'https://aistudio.google.com/apikey',
  ollamaDownload: 'https://ollama.com/download',
  ollamaModels: 'https://ollama.com/search',
  youtubeStudio: 'https://studio.youtube.com/',
  comfyui: 'https://github.com/Comfy-Org/ComfyUI/releases/latest',
  comfyuiModel: 'https://docs.comfy.org/tutorials/video/wan/wan2_2',
  postiz: 'https://platform.postiz.com/settings',
} as const
