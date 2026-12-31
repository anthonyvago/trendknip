/** What helps against an error. The message itself is in i18n/<language>/errors.ts. */
export interface NextStep {
  /** The part of the settings where the user can solve it. */
  settings?: 'ai' | 'transcription' | 'clips'
  /** Another try with this video will not help. */
  otherFile?: boolean
  /** Another try gives the same answer until something else changes. */
  noRetry?: boolean
}

const STEPS: Record<string, NextStep> = {
  ai_no_key: { settings: 'ai' },
  ai_bad_key: { settings: 'ai' },
  ai_rate_limited: { settings: 'ai' },
  ai_unreachable: { settings: 'ai' },
  ai_ollama_unreachable: { settings: 'ai' },
  ai_model_missing: { settings: 'ai' },
  ai_model_unusable: { settings: 'ai' },
  ai_model_slow: { settings: 'ai' },
  ai_ollama_settings: { settings: 'ai' },
  ai_refused: { settings: 'ai' },
  ai_bad_answer: { settings: 'ai' },
  crashed: { settings: 'transcription' },
  model_missing: { settings: 'transcription' },
  model_download_failed: { settings: 'transcription' },
  no_speech: { settings: 'transcription', otherFile: true },
  no_clips: { settings: 'clips' },
  media_missing: { otherFile: true, noRetry: true },
  file_required: { noRetry: true },
  license_changed: { noRetry: true },
  file_mismatch: { noRetry: true },
  confirm_large: { noRetry: true },
}

export const nextStep = (errorCode: string | null): NextStep => STEPS[errorCode ?? ''] ?? {}
