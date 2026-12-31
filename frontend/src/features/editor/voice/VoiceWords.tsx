import { useRef, useState } from 'react'

import type { Recording, VoicePart } from '../../../api/voice'
import { useI18n } from '../../../i18n'
import { WordInput } from '../Transcript'

/** What was said, as the captions show it. A click corrects a word; empty leaves it out. */
export function VoiceWords({
  recording,
  part,
  onEdits,
}: {
  recording: Recording
  part: VoicePart
  onEdits: (edits: VoicePart['word_edits']) => void
}) {
  const { t } = useI18n()
  const list = useRef<HTMLParagraphElement>(null)
  const [editing, setEditing] = useState<number | null>(null)

  const finish = (index: number, text: string | null, step = 0) => {
    const original = recording.words[index]!.text
    if (text !== null) {
      const edits: VoicePart['word_edits'] = { ...part.word_edits, [index]: text.trim() }
      if (text.trim() === original.trim()) delete edits[index]
      if (JSON.stringify(edits) !== JSON.stringify(part.word_edits)) onEdits(edits)
    }
    const next = index + step
    setEditing(step && recording.words[next] ? next : null)
    if (!step) {
      // Give the keyboard its place back, once the word is a button again.
      requestAnimationFrame(() =>
        list.current?.querySelector<HTMLElement>(`[data-word="${index}"]`)?.focus(),
      )
    }
  }

  return (
    <p ref={list} aria-label={t('voice.words')} role="group" className="text-sm leading-7">
      {recording.words.map((word, index) => {
        const text = part.word_edits[index] ?? word.text
        if (index === editing) {
          return (
            <WordInput
              key={index}
              text={text}
              onFinish={(value, step) => finish(index, value, step)}
            />
          )
        }
        const look = [
          index in part.word_edits ? 'italic' : '',
          text ? '' : 'line-through opacity-70',
        ]
        return (
          <button
            key={index}
            type="button"
            data-word={index}
            title={t('editor.word.correct')}
            className={`cursor-pointer rounded-tk px-[0.2em] hover:bg-surface ${look.join(' ')}`}
            onClick={() => setEditing(index)}
          >
            {text || word.text}
          </button>
        )
      })}
    </p>
  )
}
