import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(cleanup)

// One second, the default, is too short on a busy computer.
configure({ asyncUtilTimeout: 5000 })
