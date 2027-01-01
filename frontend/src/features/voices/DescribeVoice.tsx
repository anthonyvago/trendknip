import { useState } from 'react'

import { mediaUrl } from '../../api/client'
import type { CreateLanguage } from '../../api/create'
import {
  makePreviews,
  useChangeMadeVoices,
  useVoiceDesign,
  type Designer,
  type Voice,
  type VoiceFor,
  type VoicePreview,
} from '../../api/voices'
import { Button, ErrorNote, Field, Select, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Icon } from '../editor/icons'
import { playVoice, stopVoice, usePlaying } from './player'
import { VoiceKeys } from './VoiceKeys'

const LONGEST = 500
const LONGEST_NAME = 60

/** The user says what a voice sounds like, hears a few, and keeps one. */
export function DescribeVoice({
  language,
  about,
  onChosen,
}: {
  language: CreateLanguage
  about: VoiceFor
  onChosen: (voice: Voice) => void
}) {
  const { t, language: interfaceLanguage } = useI18n()
  const { data, error } = useVoiceDesign(language, about)
  const { keep } = useChangeMadeVoices()
  const playing = usePlaying()
  const [typed, setTyped] = useState<string | null>(null)
  const [wanted, setWanted] = useState<Designer | null>(null)
  const [made, setMade] = useState<{ words: string; turn: number; voices: VoicePreview[] } | null>(
    null,
  )
  const [chosen, setChosen] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<unknown>(null)

  const ready = data?.services.filter((service) => service.ready) ?? []
  const service = ready.find(({ id }) => id === wanted) ?? ready[0]
  const description = typed ?? data?.description ?? ''
  const words = JSON.stringify([service?.id, language, description.trim(), data?.text])
  // Other words are another question, and the same words again ask for other voices.
  const turn = made?.words === words ? made.turn + 1 : 0
  const cost = service?.cost.toLocaleString(interfaceLanguage, {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 3,
  })
  const isFull = service?.places ? service.places.used >= service.places.total : false
  const serviceName = (id: Designer) => t(`voices.source.${id}`)

  const make = async () => {
    if (!service || !data) return
    setBusy(true)
    setProblem(null)
    try {
      const voices = await makePreviews({
        service: service.id,
        description: description.trim(),
        language,
        text: data.text,
        turn,
        accepted: true,
      })
      setMade({ words, turn, voices })
      setChosen(voices[0]?.id ?? null)
    } catch (failure) {
      setProblem(failure)
    } finally {
      setBusy(false)
    }
  }
  const hear = (preview: VoicePreview) => {
    setProblem(null)
    if (playing === preview.id) return stopVoice()
    playVoice(preview.id, () => mediaUrl(preview.sample_url)).catch(setProblem)
  }

  return (
    <div className="grid grid-cols-1 gap-3">
      <Field label={t('voices.describe.label')} help={t('voices.describe.help')}>
        {(props) => (
          <textarea
            {...props}
            className="input min-h-20"
            maxLength={LONGEST}
            value={description}
            onChange={(event) => setTyped(event.target.value)}
          />
        )}
      </Field>
      {data && !service && (
        <div className="grid grid-cols-1 gap-3 rounded-tk border border-accent p-3 text-sm">
          <p>{t('voices.describe.needs_key')}</p>
          <VoiceKeys />
        </div>
      )}
      {ready.length > 1 && (
        <Select
          aria-label={t('voices.source')}
          className="max-w-48"
          value={service?.id}
          onChange={(event) => setWanted(event.target.value as Designer)}
        >
          {ready.map(({ id }) => (
            <option key={id} value={id}>
              {serviceName(id)}
            </option>
          ))}
        </Select>
      )}
      {service && isFull && (
        <p role="status" className="text-sm">
          {t('voices.describe.full', { total: service.places!.total })}
        </p>
      )}
      {service && !isFull && (
        <div className="grid justify-items-start gap-1.5">
          <Button
            variant={made ? 'secondary' : 'primary'}
            busy={busy}
            disabled={!description.trim()}
            onClick={() => void make()}
          >
            {t(turn ? 'voices.describe.again' : 'voices.describe.make', {
              count: service.previews,
              cost: cost ?? '',
            })}
          </Button>
          <p className="text-xs text-muted">
            {t(service.says_text ? 'voices.describe.goes' : 'voices.describe.goes.own_text', {
              name: serviceName(service.id),
            })}{' '}
            {!service.knows_price && t('voices.describe.no_price', { name: serviceName(service.id) })}
          </p>
        </div>
      )}
      <ErrorNote error={problem ?? error} />
      {made && made.voices.length > 0 && (
        <div className="grid grid-cols-1 gap-3 rounded-tk border border-line p-3">
          <ul aria-label={t('voices.describe.previews')} className="grid gap-1">
            {made.voices.map((preview, number) => {
              const label = t('voices.describe.number', { number: number + 1 })
              return (
                <li key={preview.id} className="flex items-center gap-2">
                  <Button
                    variant="quiet"
                    className="size-9 shrink-0 p-0!"
                    aria-label={t(
                      playing === preview.id ? 'create.listen.stop' : 'create.listen.name',
                      { name: label },
                    )}
                    onClick={() => hear(preview)}
                  >
                    <Icon name={playing === preview.id ? 'pause' : 'play'} />
                  </Button>
                  <label className="flex flex-1 cursor-pointer items-center gap-2 py-1 text-sm">
                    <input
                      type="radio"
                      name="voice-preview"
                      className="accent-accent"
                      checked={chosen === preview.id}
                      onChange={() => setChosen(preview.id)}
                    />
                    {label}
                  </label>
                </li>
              )
            })}
          </ul>
          <Field label={t('voices.describe.name')}>
            {(props) => (
              <TextInput
                {...props}
                className="max-w-64"
                maxLength={LONGEST_NAME}
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            )}
          </Field>
          <Button
            variant="primary"
            className="justify-self-start"
            busy={keep.isPending}
            disabled={!chosen}
            onClick={() =>
              chosen &&
              keep.mutate(
                { preview_id: chosen, name: name.trim() || t('voices.describe.my_voice') },
                {
                  onSuccess: ({ voice }) => {
                    setMade(null)
                    setName('')
                    onChosen(voice)
                  },
                },
              )
            }
          >
            {t('voices.use')}
          </Button>
          <ErrorNote error={keep.error} />
        </div>
      )}
    </div>
  )
}
