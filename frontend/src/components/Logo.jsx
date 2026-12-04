import { useId } from 'react'
import { BAND_INNER, BAND_OUTER, MARK_BOX, SPARK } from '../lib/logoPaths'

const VIEW = `${MARK_BOX.x} ${MARK_BOX.y} ${MARK_BOX.size} ${MARK_BOX.size}`

export function LogoMark({ className = 'h-6 w-6' }) {
  const id = useId().replace(/:/g, '')
  const url = (name) => `url(#${id}${name})`
  return (
    <svg viewBox={VIEW} className={className} aria-hidden="true">
      <defs>
        <linearGradient id={`${id}a`} x1="190" y1="110" x2="960" y2="960" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#F5F2FF" />
          <stop offset="0.42" stopColor="#B9A2FD" />
          <stop offset="1" stopColor="#7C4DEB" />
        </linearGradient>
        <linearGradient id={`${id}b`} x1="800" y1="330" x2="420" y2="1150" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#C9B8FF" />
          <stop offset="0.5" stopColor="#8B5CF6" />
          <stop offset="1" stopColor="#5B30C9" />
        </linearGradient>
        <radialGradient id={`${id}s`} cx="625" cy="632" r="150" gradientUnits="userSpaceOnUse">
          <stop offset="0.25" stopColor="#FFFFFF" />
          <stop offset="1" stopColor="#CDBDFF" />
        </radialGradient>
        <radialGradient id={`${id}g`}>
          <stop offset="0" stopColor="#A78BFA" stopOpacity="0.55" />
          <stop offset="1" stopColor="#A78BFA" stopOpacity="0" />
        </radialGradient>
      </defs>
      <path d={BAND_OUTER} fill={url('a')} />
      <path d={BAND_INNER} fill={url('b')} />
      <circle cx="625" cy="632" r="190" fill={url('g')} />
      <path d={SPARK} fill={url('s')} />
    </svg>
  )
}

/** The mark on its tile, with the wordmark. */
export function Logo({ className = '', withText = true }) {
  return (
    <span className={`group inline-flex items-center gap-2.5 ${className}`}>
      <span className="logo-tile grid h-9 w-9 shrink-0 place-items-center rounded-[11px]">
        <LogoMark className="h-[27px] w-[27px] transition-transform duration-500 group-hover:scale-105" />
      </span>
      {withText && (
        <span className="whitespace-nowrap text-[15px] tracking-tight">
          <span className="font-semibold text-fg">PEKKA</span> <span className="font-normal text-muted">Guard</span>
        </span>
      )}
    </span>
  )
}
