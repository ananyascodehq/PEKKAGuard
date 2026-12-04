import { useEffect, useRef } from 'react'
import { animate, useReducedMotion } from 'framer-motion'

/** A whole number that rolls to its new value. Writes to the DOM directly: no re-render per frame. */
export default function AnimatedNumber({ value }) {
  const ref = useRef(null)
  const shown = useRef(0)
  const reduce = useReducedMotion()

  useEffect(() => {
    const write = (n) => {
      shown.current = n
      if (ref.current) ref.current.textContent = Math.round(n)
    }
    if (reduce) return write(value)
    const run = animate(shown.current, value, { duration: 0.6, ease: [0.22, 1, 0.36, 1], onUpdate: write })
    return () => run.stop()
  }, [value, reduce])

  return <span ref={ref}>{Math.round(shown.current)}</span>
}
