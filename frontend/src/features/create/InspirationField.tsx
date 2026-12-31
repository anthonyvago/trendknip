import { useMutation } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'

import { pickFiles } from '../../api/bridge'
import { ApiError, mediaUrl } from '../../api/client'
import type { CreationOptions } from '../../api/create'
import {
  addInspiration,
  isUsable,
  makeLook,
  removeInspiration,
  useInspirations,
  useMyCharacters,
  useMyLooks,
  type Example,
} from '../../api/inspiration'
import type { Character, Look } from '../../api/look'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, Dialog, ErrorNote, TextInput, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useDropTarget } from '../projects/dropTarget'
import { completeLink, looksLikeLink } from '../links/url'
import { MAX_CHARACTERS } from './characters'
import { LookCard } from './LookCard'

const FILES = ['mp4', 'mov', 'mkv', 'webm', 'm4v', 'png', 'jpg', 'jpeg', 'webp', 'txt']

type Style = Pick<CreationOptions, 'look' | 'characters' | 'inspirations'>

/** Examples that the videos may look like, and the look that the app made of them. */
export function InspirationField({
  value,
  onChange,
  pasted,
}: {
  value: Style
  onChange: (change: Partial<Style>) => void
  /** Files pasted anywhere in the form. Each new list is added once. */
  pasted: File[]
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { look, characters, inspirations } = value
  const [open, setOpen] = useState(false)
  const [link, setLink] = useState('')
  const { items } = useInspirations(inspirations)
  const myLooks = useMyLooks()
  const myCharacters = useMyCharacters()
  /** Examples that wait for the answer whether an AI may see them. */
  const [asking, setAsking] = useState<{ examples: Example[]; server: string } | null>(null)
  const withoutAi = useRef(false)
  const accepted = useSettings().data?.general.ai_pictures_accepted ?? []
  const agree = useUpdateSettings()
  const latest = useRef(value)
  useEffect(() => {
    latest.current = value
  })

  const add = useMutation({
    mutationFn: async (examples: Example[]) => {
      for (const [index, example] of examples.entries()) {
        try {
          const added = await addInspiration(example, withoutAi.current)
          const known = latest.current.inspirations
          latest.current = { ...latest.current, inspirations: [...known, added.id] }
          onChange({ inspirations: latest.current.inspirations })
        } catch (error) {
          if (!(error instanceof ApiError) || error.code !== 'ai_notice_required') throw error
          return setAsking({
            examples: examples.slice(index),
            server: String(error.data.server ?? error.data.provider),
          })
        }
      }
      setLink('')
    },
  })
  const addAll = (examples: Example[]) => {
    if (!examples.length) return
    setOpen(true)
    add.mutate(examples)
  }
  const addFiles = (files: (string | File)[]) =>
    addAll(files.map((file) => (typeof file === 'string' ? { path: file } : { file })))
  const goOn = () => {
    const waiting = asking?.examples ?? []
    setAsking(null)
    add.mutate(waiting)
  }
  const answer = (allowed: boolean) => {
    if (!asking) return
    withoutAi.current = !allowed
    if (!allowed) return goOn()
    agree.mutate(
      { general: { ai_pictures_accepted: [...new Set([...accepted, asking.server])] } },
      { onSuccess: goOn },
    )
  }
  // Dropped files are examples here, and not new projects.
  useDropTarget(addFiles, t('create.inspiration.drop'))
  const taken = useRef(pasted)
  useEffect(() => {
    if (taken.current === pasted) return
    taken.current = pasted
    addFiles(pasted)
  })

  // One look out of everything that is ready, made again when an example comes or goes.
  const ready = items.filter(isUsable).map(({ id }) => id)
  const reading = items.some(({ status }) => status === 'reading')
  const combine = useMutation({
    mutationFn: makeLook,
    onSuccess: (made: { look: Look; characters: Character[] }) => onChange(made),
  })
  const basis = ready.join()
  const madeOf = useRef(look ? basis : '')
  // What the user changed by hand is only replaced when they ask for it.
  const [byHand, setByHand] = useState(false)
  const outdated = !reading && basis !== '' && madeOf.current !== basis
  const { mutate: makeOne } = combine
  const makeAgain = useCallback(() => {
    madeOf.current = basis
    setByHand(false)
    makeOne(basis.split(','))
  }, [basis, makeOne])
  useEffect(() => {
    if (outdated && !byHand) makeAgain()
  }, [outdated, byHand, makeAgain])

  const used = look !== null || characters.length > 0 || inspirations.length > 0
  const shownCharacters = myCharacters.items.filter(({ id }) =>
    characters.every((other) => other.id !== id),
  )

  return (
    <details
      open={open || used}
      onToggle={(event) => setOpen(event.currentTarget.open)}
      className="rounded-tk border border-line"
    >
      <summary className="cursor-pointer rounded-tk px-4 py-2.5 text-sm font-medium">
        {t('create.inspiration')}{' '}
        <span className="font-normal text-muted">{t('create.inspiration.optional')}</span>
      </summary>
      <div className="grid grid-cols-1 gap-4 px-4 pb-4">
        <p className="max-w-prose text-xs text-muted">{t('create.inspiration.help')}</p>
        <div className="flex flex-wrap gap-2">
          <TextInput
            aria-label={t('create.inspiration.link')}
            placeholder={t('create.inspiration.link')}
            inputMode="url"
            className="min-w-52 flex-1"
            value={link}
            onChange={(event) => setLink(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== 'Enter' || event.ctrlKey || event.metaKey) return
              // Enter would make the videos.
              event.preventDefault()
              if (looksLikeLink(link)) addAll([{ url: completeLink(link) }])
            }}
          />
          <Button
            disabled={!looksLikeLink(link)}
            busy={add.isPending}
            onClick={() => addAll([{ url: completeLink(link) }])}
          >
            {t('create.inspiration.add')}
          </Button>
          <Button
            busy={add.isPending}
            onClick={() =>
              void pickFiles([{ name: t('create.inspiration.files'), extensions: FILES }]).then(
                addFiles,
              )
            }
          >
            {t('create.inspiration.choose')}
          </Button>
        </div>
        {items.length > 0 && (
          <ul aria-label={t('create.inspiration')} className="grid gap-2">
            {items.map(({ id, name, status, error_code, limited, thumbnails, embed_url }) => (
              <li key={id} className="flex flex-wrap items-center gap-3 text-sm">
                <span className="flex shrink-0 gap-1">
                  {thumbnails.slice(0, 3).map((picture) => (
                    <img
                      key={picture}
                      src={mediaUrl(picture)}
                      alt=""
                      className="h-10 w-14 rounded-tk object-cover"
                    />
                  ))}
                </span>
                <span className="grid min-w-0 flex-1">
                  <span className="truncate">{name}</span>
                  {status === 'reading' && (
                    <span role="status" className="text-xs text-muted">
                      {t('create.inspiration.reading')}
                    </span>
                  )}
                  {status === 'failed' && (
                    <span role="alert" className="text-xs text-bad">
                      {errorText(error_code ?? 'internal')}
                    </span>
                  )}
                  {status === 'ready' && limited && (
                    <span className="text-xs text-muted">
                      {t(
                        embed_url && !thumbnails.length
                          ? 'create.inspiration.youtube'
                          : 'create.inspiration.limited',
                      )}
                    </span>
                  )}
                </span>
                <Button
                  variant="quiet"
                  aria-label={t('create.inspiration.remove_name', { name })}
                  onClick={() => {
                    onChange({ inspirations: inspirations.filter((other) => other !== id) })
                    void removeInspiration(id).catch(() => undefined)
                  }}
                >
                  {t('create.story.remove')}
                </Button>
                {/* To watch it and make a screenshot. Nothing may cover the official player. */}
                {embed_url && limited && (
                  <iframe
                    src={mediaUrl(embed_url)}
                    title={t('discover.player', { title: name })}
                    allow="fullscreen; encrypted-media; picture-in-picture"
                    allowFullScreen
                    referrerPolicy="strict-origin-when-cross-origin"
                    className="aspect-video w-full max-w-md rounded-tk bg-bg"
                  />
                )}
              </li>
            ))}
          </ul>
        )}
        <ErrorNote error={add.error ?? combine.error} />
        {combine.isPending && (
          <p role="status" className="text-sm text-muted">
            {t('create.look.making')}
          </p>
        )}
        <LookCard
          look={look}
          characters={characters}
          onLook={(changed) => {
            setByHand(true)
            onChange({ look: changed })
          }}
          onCharacters={(changed) => {
            setByHand(true)
            onChange({ characters: changed })
          }}
        />
        {outdated && byHand && (
          <Button className="justify-self-start" busy={combine.isPending} onClick={makeAgain}>
            {t('create.look.again')}
          </Button>
        )}
        {(myLooks.items.length > 0 || shownCharacters.length > 0) && (
          <div className="flex flex-wrap gap-2">
            {myLooks.items.length > 0 && (
              <SavedChoice
                label={t('create.looks.mine')}
                items={myLooks.items}
                onChoose={(id) =>
                  onChange({ look: myLooks.items.find((saved) => saved.id === id)! })
                }
              />
            )}
            {shownCharacters.length > 0 && characters.length < MAX_CHARACTERS && (
              <SavedChoice
                label={t('create.characters.mine')}
                items={shownCharacters}
                onChoose={(id) =>
                  onChange({
                    characters: [...characters, shownCharacters.find((saved) => saved.id === id)!],
                  })
                }
              />
            )}
          </div>
        )}
      </div>
      {asking && (
        <Dialog
          title={t('create.inspiration.ai.title')}
          onClose={() => setAsking(null)}
          footer={
            <>
              <Button onClick={() => answer(false)}>{t('create.inspiration.ai.no')}</Button>
              <Button variant="primary" busy={agree.isPending} onClick={() => answer(true)}>
                {t('create.inspiration.ai.yes')}
              </Button>
            </>
          }
        >
          <p>{t('create.inspiration.ai.text', { server: asking.server })}</p>
          <p className="text-muted">{t('create.inspiration.ai.people')}</p>
          <ErrorNote error={agree.error} />
        </Dialog>
      )}
    </details>
  )
}

/** A list of saved things of which one is added at once. */
function SavedChoice({
  label,
  items,
  onChoose,
}: {
  label: string
  items: { id: string; name: string }[]
  onChoose: (id: string) => void
}) {
  return (
    <select
      aria-label={label}
      value=""
      onChange={(event) => onChoose(event.target.value)}
      className="cursor-pointer rounded-tk border border-line bg-surface px-2 py-1.5 text-sm hover:border-muted"
    >
      <option value="" disabled>
        {label}
      </option>
      {items.map(({ id, name }) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </select>
  )
}
