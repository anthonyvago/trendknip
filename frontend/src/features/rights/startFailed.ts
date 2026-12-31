import { createContext } from 'react'

import { ApiError } from '../../api/client'

/** Whether an analysis did not start because of the AI. */
export const isAboutAi = (error: unknown) =>
  error instanceof ApiError && error.code.startsWith('ai_')

/** True once the start said what is wrong with the AI, so it is not said twice. */
export const StartFailed = createContext(false)
