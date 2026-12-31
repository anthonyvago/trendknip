import type { FullConfig } from '@playwright/test'

/** `--workers` on the command line goes above the configuration, so check it here. */
export default function check({ workers }: FullConfig) {
  if (workers > 1) {
    throw new Error(
      'All interface tests use the same backend, so only one can run at a time. To go faster, ' +
        'run two parts next to each other: TK_PORT_OFFSET=1 with --shard=1/2, and ' +
        'TK_PORT_OFFSET=2 with --shard=2/2.',
    )
  }
}
