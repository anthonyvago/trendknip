import { request } from '../../api/client'
import type { TestResult } from './ConnectionTest'

export const testYoutubeKey = () => request<TestResult>('POST', '/api/discover/test-key')
export const testPostiz = () => request<TestResult>('POST', '/api/publish/test')
