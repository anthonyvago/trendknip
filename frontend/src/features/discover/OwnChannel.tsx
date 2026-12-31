import { useState, type FormEvent } from 'react'

import { useAddSource } from '../../api/discover'
import { Button, ErrorNote, Field, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { feedChanged } from './session'

/** Asks for the channel of the user. Needs a YouTube key. */
export function OwnChannelForm() {
  const { t } = useI18n()
  const add = useAddSource()
  const [channel, setChannel] = useState('')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    const asked = Date.now()
    add.mutate(
      { kind: 'channel', params: { channel_id: channel.trim() }, own: true },
      {
        onSuccess: () => {
          setChannel('')
          feedChanged(asked)
        },
      },
    )
  }
  return (
    <form onSubmit={submit} className="grid w-full max-w-md gap-3 text-left">
      <Field label={t('discover.own_channel')} help={t('discover.channel.help')}>
        {(props) => (
          <TextInput
            {...props}
            required
            value={channel}
            placeholder="@"
            onChange={(event) => setChannel(event.target.value)}
          />
        )}
      </Field>
      <ErrorNote error={add.error} />
      <Button type="submit" className="justify-self-start" busy={add.isPending}>
        {t('discover.own_channel.add')}
      </Button>
    </form>
  )
}
