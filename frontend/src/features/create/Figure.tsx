import { useFigure } from '../../api/inspiration'
import type { Character } from '../../api/look'

/** The character as the videos draw it. */
export function Figure({ character, className = '' }: { character: Character; className?: string }) {
  const picture = useFigure(character)
  return (
    <div className={`grid place-items-center overflow-hidden rounded-tk bg-bg ${className}`}>
      {picture && <img src={picture} alt="" className="max-h-full max-w-full object-contain" />}
    </div>
  )
}
