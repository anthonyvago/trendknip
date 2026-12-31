import type { FullConfig } from '@playwright/test'

/** `--workers` on the command line goes above the configuration, so check it here. */
export default function check({ workers }: FullConfig) {
  if (workers > 1) {
    throw new Error(
      'All interface tests use the same backend, so only one can run at a time. To go faster, ' +
        'run two parts in two checkouts: --shard=1/2 and --shard=2/2, each with its own ' +
        'TK_PORT_OFFSET.',
    )
  }
}
