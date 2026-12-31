import type { ApprovedClip, Problem } from '../../api/publish'
import { Button, Select, TextInput, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { addDays, dayKey } from './dates'
import type { Draft, UpdateDraft } from './draft'
import { CheckedField, Step } from './parts'
import { useProblemText } from './problems'
import { isSpread, moved, partOf, plannedFor, type Spread } from './spread'

const SPREADS: Spread[] = ['same', 'day', 'two_days', 'weekdays']
/** Monday first. Any week will do. */
const WEEK = Array.from({ length: 7 }, (_, index) => addDays(new Date(2027, 0, 4), index))

/** Order, dates, and numbering, when there is more than one clip. */
export function SpreadStep({
  clips,
  draft,
  update,
  problems,
}: {
  clips: ApprovedClip[]
  draft: Draft
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t, language } = useI18n()
  const problemText = useProblemText()
  const planning = draft.mode === 'schedule'
  const spread = isSpread(draft, clips)
  const planned = plannedFor(draft, clips)

  const move = (from: number, to: number) =>
    // Dates belong to the place in the series, so changes by hand no longer fit.
    update(() => ({ clipIds: moved(clips, from, to).map(({ id }) => id), dates: {} }))

  return (
    <Step title={t('publish.spread.title')} help={t('publish.spread.help')}>
      {planning ? (
        <div className="grid max-w-md gap-3">
          <CheckedField label={t('publish.spread.how')}>
            {(control) => (
              <Select
                {...control}
                value={draft.spread}
                onChange={(event) =>
                  update(() => ({ spread: event.target.value as Spread, dates: {} }))
                }
              >
                {SPREADS.map((option) => (
                  <option key={option} value={option}>
                    {t(`publish.spread.${option}`)}
                  </option>
                ))}
              </Select>
            )}
          </CheckedField>
          {draft.spread === 'weekdays' && (
            <fieldset className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
              <legend className="mb-1.5 font-medium">{t('publish.spread.days')}</legend>
              {WEEK.map((date) => (
                <label key={date.getDay()} className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    className="size-4 accent-accent"
                    checked={draft.weekdays.includes(date.getDay())}
                    onChange={() =>
                      update(({ weekdays }) => ({
                        dates: {},
                        weekdays: weekdays.includes(date.getDay())
                          ? weekdays.filter((day) => day !== date.getDay())
                          : [...weekdays, date.getDay()],
                      }))
                    }
                  />
                  {date.toLocaleDateString(language, { weekday: 'short' })}
                </label>
              ))}
            </fieldset>
          )}
          {spread && !draft.day && <p className="text-sm">{t('publish.spread.first')}</p>}
        </div>
      ) : (
        <p className="text-sm text-muted">{t('publish.spread.only_schedule')}</p>
      )}

      <Toggle
        label={t('publish.series.toggle')}
        help={t('publish.series.help')}
        checked={draft.series}
        onChange={(series) =>
          update((current) => ({
            series,
            seriesText: current.seriesText || t('publish.series.default'),
          }))
        }
      />
      {draft.series && (
        <div className="max-w-md">
          <CheckedField
            label={t('publish.series.text')}
            help={t('publish.series.text.help', { example: partOf(draft, 0, clips.length) })}
          >
            {(control) => (
              <TextInput
                {...control}
                maxLength={40}
                value={draft.seriesText}
                onChange={(event) => update(() => ({ seriesText: event.target.value }))}
              />
            )}
          </CheckedField>
        </div>
      )}

      <ol className="divide-y divide-line">
        {clips.map((clip, index) => {
          const problem = problems.find(
            ({ field, clipId }) => field === 'scheduled_at' && clipId === clip.id,
          )
          const change = (part: { day?: string; time?: string }) =>
            update(({ dates }) => ({
              dates: { ...dates, [clip.id]: { ...planned[index]!, ...part } },
            }))
          return (
            <li key={clip.id} className="grid gap-1 py-2.5">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                <span className="w-5 text-sm text-muted tabular-nums">{index + 1}</span>
                <span className="min-w-40 flex-1 text-sm font-medium break-words">{clip.title}</span>
                {spread && draft.day && (
                  <span className="flex gap-2">
                    <TextInput
                      type="date"
                      className="aria-invalid:border-bad"
                      aria-label={t('publish.spread.day_of', { title: clip.title })}
                      aria-invalid={problem !== undefined}
                      min={dayKey(new Date())}
                      value={planned[index]!.day}
                      onChange={(event) => change({ day: event.target.value })}
                    />
                    <TextInput
                      type="time"
                      className="aria-invalid:border-bad"
                      aria-label={t('publish.spread.time_of', { title: clip.title })}
                      aria-invalid={problem !== undefined}
                      value={planned[index]!.time}
                      onChange={(event) => change({ time: event.target.value })}
                    />
                  </span>
                )}
                <span className="flex">
                  <Button
                    variant="quiet"
                    aria-label={t('publish.spread.up', { title: clip.title })}
                    aria-disabled={index === 0 || undefined}
                    onClick={() => index > 0 && move(index, index - 1)}
                  >
                    ↑
                  </Button>
                  <Button
                    variant="quiet"
                    aria-label={t('publish.spread.down', { title: clip.title })}
                    aria-disabled={index === clips.length - 1 || undefined}
                    onClick={() => index < clips.length - 1 && move(index, index + 1)}
                  >
                    ↓
                  </Button>
                </span>
              </div>
              {problem && <p className="text-xs text-bad">{problemText(problem)}</p>}
            </li>
          )
        })}
      </ol>
    </Step>
  )
}
