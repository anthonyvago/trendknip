import { request } from '../../api/client'
import type { TestResult } from './ConnectionTest'

export const testPostiz = () => request<TestResult>('POST', '/api/publish/test')
