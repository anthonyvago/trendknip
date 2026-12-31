/** The microphone. It is on from `record` until `stop` or `cancel`, and never otherwise. */

/** The backend refuses a longer recording. */
export const LONGEST_S = 120

/** The first one the webview can make. WKWebView makes mp4, WebView2 makes webm. */
const KINDS = ['audio/webm;codecs=opus', 'audio/mp4']

export interface Recorder {
  /** How loud it is now, 0..1. */
  level: () => number
  /** Turn the microphone off. The sound follows. */
  stop: () => void
}

/** An error code of the interface, for what a browser says about a microphone. */
function codeOf(error: unknown): string {
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'microphone_denied'
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'microphone_missing'
  if (name === 'NotReadableError' || name === 'AbortError') return 'microphone_busy'
  return 'microphone_failed'
}

/**
 * Resolves once it records, and rejects with an error code. `onSound` gets the sound once,
 * also when the microphone is unplugged. After `signal` there is no sound.
 */
export async function record(
  signal: AbortSignal,
  onSound: (sound: Blob) => void,
): Promise<Recorder> {
  // Missing where the system offers no microphone to the app at all.
  const devices = navigator.mediaDevices as MediaDevices | undefined
  if (!devices?.getUserMedia || typeof MediaRecorder === 'undefined') throw 'microphone_missing'

  let stream: MediaStream
  try {
    stream = await devices.getUserMedia({
      // Nothing else plays meanwhile, and removing echo makes a voice sound thin.
      audio: {
        echoCancellation: false,
        noiseSuppression: true,
        autoGainControl: true,
      },
    })
  } catch (error) {
    throw codeOf(error)
  }
  const turnOff = () => stream.getTracks().forEach((track) => track.stop())
  if (signal.aborted) {
    turnOff()
    throw 'cancelled'
  }

  try {
    const mimeType = KINDS.find((kind) => MediaRecorder.isTypeSupported(kind))
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : {})
    const context = new AudioContext()
    const meter = context.createAnalyser()
    context.createMediaStreamSource(stream).connect(meter)
    const samples = new Float32Array(meter.fftSize)

    const pieces: Blob[] = []
    recorder.addEventListener('dataavailable', ({ data }) => pieces.push(data))
    recorder.addEventListener('stop', () => {
      turnOff()
      void context.close()
      if (!signal.aborted) onSound(new Blob(pieces, { type: recorder.mimeType }))
    })
    const stop = () => {
      if (recorder.state !== 'inactive') recorder.stop()
      turnOff()
    }
    stream.getAudioTracks()[0]?.addEventListener('ended', stop)
    signal.addEventListener('abort', stop, { once: true })
    recorder.start()
    return {
      level: () => {
        meter.getFloatTimeDomainData(samples)
        return Math.min(
          1,
          samples.reduce((top, value) => Math.max(top, Math.abs(value)), 0),
        )
      },
      stop,
    }
  } catch {
    turnOff()
    throw 'microphone_failed'
  }
}
