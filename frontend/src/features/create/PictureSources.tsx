import { useCreateChoices } from '../../api/create'
import { ErrorNote, useErrorText } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { DRAWN } from './options'
import { PICTURE_SETTINGS } from './pictureSettings'

export function useSourceName() {
  const { t } = useI18n()
  return (id: string) => {
    const key = `create.source.${id}`
    return hasMessage(key) ? t(key) : id
  }
}

/** Which sources of pictures may be used, the most wanted first. */
export function PictureSources({
  value,
  onChange,
  withSettings = false,
  real = false,
}: {
  value: string[]
  onChange: (sources: string[]) => void
  /** Show the settings of each source below it. */
  withSettings?: boolean
  /** For a video with real pictures: without the drawings. */
  real?: boolean
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const name = useSourceName()
  const choices = useCreateChoices()
  const all = choices.data?.pictures ?? []
  const isStock = (id: string) => id === 'pexels' || id === 'pixabay'
  // Free videos of real people are what most people need then, so they go first.
  const known = real
    ? [...all.filter(({ id }) => isStock(id)), ...all.filter(({ id }) => !isStock(id) && id !== DRAWN)]
    : all
  // What is chosen in its order, then the rest. Drawn is the last resort, so it stays last.
  const order = [
    ...value.filter((id) => id !== DRAWN && known.some((source) => source.id === id)),
    ...known.map(({ id }) => id).filter((id) => id !== DRAWN && !value.includes(id)),
    ...known.map(({ id }) => id).filter((id) => id === DRAWN),
  ]
  const chosen = order.filter((id) => id !== DRAWN && value.includes(id))
  const store = (sources: string[]) => onChange(real ? sources : [...sources, DRAWN])
  // What the user made themselves fits best, so it goes first.
  const use = (id: string) => {
    if (!value.includes(id)) store(id === 'own' ? [id, ...chosen] : [...chosen, id])
  }
  const moveUp = (id: string) => {
    const place = chosen.indexOf(id)
    const moved = [...chosen]
    moved.splice(place, 1)
    moved.splice(place - 1, 0, id)
    store(moved)
  }

  return (
    <>
      <ErrorNote error={choices.error} />
      <ul className="grid gap-2">
        {order.map((id) => {
          const { ready, error_code, costs, online } = known.find((source) => source.id === id)!
          const help = `create.source.${id}.help`
          const Own = withSettings ? PICTURE_SETTINGS[id] : undefined
          const facts = [
            t(costs ? 'create.source.paid' : 'create.source.free'),
            online && t('create.source.online'),
          ].filter(Boolean)
          return (
            <li key={id} className="grid gap-3 rounded-tk border border-line bg-surface p-3">
              <div className="flex items-start gap-3">
                <label className="flex min-w-0 grow cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={id === DRAWN || value.includes(id)}
                    disabled={id === DRAWN || (!ready && !value.includes(id))}
                    onChange={(event) =>
                      store(
                        event.target.checked
                          ? [...chosen, id]
                          : chosen.filter((other) => other !== id),
                      )
                    }
                    className="mt-0.5 size-4 shrink-0 accent-accent"
                  />
                  <span className="grid gap-0.5">
                    <span className="text-sm font-medium">{name(id)}</span>
                    {hasMessage(help) && <span className="text-xs text-muted">{t(help)}</span>}
                    <span className="text-xs text-muted">{facts.join(' · ')}</span>
                    {!ready && error_code && (
                      <span className="text-xs text-bad">{errorText(error_code)}</span>
                    )}
                  </span>
                </label>
                {chosen.indexOf(id) > 0 && (
                  <button
                    type="button"
                    className="btn btn-quiet shrink-0 px-2"
                    aria-label={t('create.source.first_name', { name: name(id) })}
                    onClick={() => moveUp(id)}
                  >
                    {t('create.source.first')}
                  </button>
                )}
              </div>
              {Own && <Own onReady={() => use(id)} />}
            </li>
          )
        })}
      </ul>
    </>
  )
}
