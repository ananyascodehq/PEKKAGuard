import { useEffect, useRef } from 'react'
import { useGuardStore } from '../store/useGuardStore'
import { BAND_INNER, BAND_OUTER, MARK_BOX, SPARK } from '../lib/logoPaths'

const COLORS = { ALLOW: '#3DD68C', ASK: '#F5B83D', PENDING: '#F5B83D', BLOCK: '#F2555A' }
const DEG = Math.PI / 180
const GATES = {
  ALLOW: { angle: 150 * DEG, label: 'Allowed', color: COLORS.ALLOW },
  ASK: { angle: 90 * DEG, label: 'Needs approval', color: COLORS.ASK },
  BLOCK: { angle: 30 * DEG, label: 'Blocked', color: COLORS.BLOCK },
}
const gateOf = (d) => (d === 'PENDING' ? 'ASK' : d)
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)
const T1 = 0.55, T2 = 0.4, T3 = 0.6 // phase durations (s)

/**
 * The control-room centrepiece: every tool call flies in from the top,
 * passes through the 5 checks around the core, then exits to its gate.
 */
export default function DecisionRing({ counts }) {
  const wrapRef = useRef(null)
  const canvasRef = useRef(null)
  const state = useRef({ particles: [], shards: [], gateFlash: { ALLOW: 0, ASK: 0, BLOCK: 0 }, checkFlash: 0, checkColor: COLORS.ALLOW, w: 0, h: 0, dpr: 1 })
  const countsRef = useRef(counts)
  countsRef.current = counts
  const pendingRef = useRef(0)
  pendingRef.current = useGuardStore((s) => s.pendingIds.length)

  // spawn a particle whenever a new event arrives
  useEffect(() => {
    let last = null
    return useGuardStore.subscribe((s) => {
      const f = s.lastFlash
      if (!f || f === last) return
      last = f
      const a0 = (-150 + Math.random() * 120) * DEG
      const st = state.current
      st.particles.push({ a0, decision: f.decision, guardOff: !!f.guard_off, t: 0, trail: [] })
      if (st.particles.length > 40) st.particles.shift()
    })
  }, [])

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const st = state.current
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    const resize = () => {
      const r = wrapRef.current.getBoundingClientRect()
      st.dpr = Math.min(2, window.devicePixelRatio || 1)
      st.w = r.width
      st.h = r.height
      canvas.width = r.width * st.dpr
      canvas.height = r.height * st.dpr
    }
    resize()
    const ro = new ResizeObserver(resize)
    ro.observe(wrapRef.current)

    let raf
    let prev = performance.now()
    const frame = (now) => {
      const dt = Math.min(0.05, (now - prev) / 1000)
      prev = now
      draw(ctx, st, dt, countsRef.current, pendingRef.current, reduce)
      raf = requestAnimationFrame(frame)
    }
    raf = requestAnimationFrame(frame)
    return () => {
      cancelAnimationFrame(raf)
      ro.disconnect()
    }
  }, [])

  return (
    <div ref={wrapRef} className="relative h-full w-full">
      <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" role="img" aria-label="Live view of tool calls passing through PEKKA Guard and leaving as allowed, needs approval or blocked" />
    </div>
  )
}

function geometry(st) {
  const { w, h } = st
  const R = Math.min(w * 0.34, h * 0.36)
  return { cx: w / 2, cy: h * 0.45, R, rc: R * 0.2, rk: R * 0.3, rg: R * 0.9 }
}

function polar(cx, cy, r, a) {
  return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]
}

function draw(ctx, st, dt, counts, pending, reduce) {
  const { dpr } = st
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, st.w, st.h)
  const g = geometry(st)
  const { cx, cy, R, rc, rk, rg } = g

  // backdrop rings
  ctx.lineWidth = 1
  for (const [r, a] of [[R, 0.09], [R * 0.66, 0.06], [rk + 14, 0.05]]) {
    ctx.strokeStyle = `rgba(236,236,241,${a})`
    ctx.beginPath()
    ctx.arc(cx, cy, r, 0, Math.PI * 2)
    ctx.stroke()
  }
  // ticks on the intake arc
  ctx.strokeStyle = 'rgba(236,236,241,0.14)'
  for (let a = -150; a <= -30; a += 6) {
    const [x1, y1] = polar(cx, cy, R, a * DEG)
    const [x2, y2] = polar(cx, cy, R + (a % 30 === 0 ? 8 : 4), a * DEG)
    ctx.beginPath()
    ctx.moveTo(x1, y1)
    ctx.lineTo(x2, y2)
    ctx.stroke()
  }
  ctx.font = '500 11px "Geist Variable", system-ui, sans-serif'
  ctx.fillStyle = 'rgba(139,139,154,0.9)'
  ctx.textAlign = 'center'
  ctx.fillText('Tool calls from AI agents', cx, cy - R - 16)

  // gates
  for (const key of Object.keys(GATES)) {
    const gate = GATES[key]
    st.gateFlash[key] = Math.max(0, st.gateFlash[key] - dt * 1.6)
    const isPendingGate = key === 'ASK' && pending > 0
    const flash = Math.max(st.gateFlash[key], isPendingGate ? 0.45 + 0.35 * Math.sin(performance.now() / 260) : 0)
    ctx.lineCap = 'round'
    ctx.lineWidth = 6
    ctx.strokeStyle = hexA(gate.color, 0.16 + flash * 0.7)
    ctx.shadowColor = gate.color
    ctx.shadowBlur = 18 * flash
    ctx.beginPath()
    ctx.arc(cx, cy, rg, gate.angle - 15 * DEG, gate.angle + 15 * DEG)
    ctx.stroke()
    ctx.shadowBlur = 0

    const [lx, ly] = polar(cx, cy, rg + 30, gate.angle)
    ctx.textAlign = key === 'ALLOW' ? 'right' : key === 'BLOCK' ? 'left' : 'center'
    const ox = key === 'ALLOW' ? 10 : key === 'BLOCK' ? -10 : 0
    ctx.font = '600 22px "Geist Variable", system-ui, sans-serif'
    ctx.fillStyle = gate.color
    ctx.fillText(String(counts?.[key] ?? 0), lx + ox, ly + (key === 'ASK' ? 8 : 4))
    ctx.font = '500 12px "Geist Variable", system-ui, sans-serif'
    ctx.fillStyle = 'rgba(236,236,241,0.72)'
    ctx.fillText(gate.label, lx + ox, ly + (key === 'ASK' ? 26 : 22))
  }

  // check segments around the core
  st.checkFlash = Math.max(0, st.checkFlash - dt * 2.2)
  const segs = 5
  for (let i = 0; i < segs; i++) {
    const a0 = -90 * DEG + (i * 2 * Math.PI) / segs + 6 * DEG
    const a1 = a0 + (2 * Math.PI) / segs - 12 * DEG
    ctx.lineWidth = 3
    ctx.lineCap = 'round'
    const lit = st.checkFlash * (0.6 + 0.4 * Math.sin(performance.now() / 70 + i))
    ctx.strokeStyle = lit > 0.05 ? hexA(st.checkColor, 0.25 + lit * 0.75) : 'rgba(139,92,246,0.35)'
    ctx.beginPath()
    ctx.arc(cx, cy, rk, a0, a1)
    ctx.stroke()
  }

  // core
  const grad = ctx.createRadialGradient(cx, cy - rc * 0.4, rc * 0.1, cx, cy, rc * 1.6)
  grad.addColorStop(0, 'rgba(167,139,250,0.55)')
  grad.addColorStop(0.55, 'rgba(91,48,201,0.35)')
  grad.addColorStop(1, 'rgba(91,48,201,0)')
  ctx.fillStyle = grad
  ctx.beginPath()
  ctx.arc(cx, cy, rc * 1.6, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = '#15151D'
  ctx.strokeStyle = 'rgba(167,139,250,0.6)'
  ctx.lineWidth = 1.2
  ctx.beginPath()
  ctx.arc(cx, cy, rc, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()
  drawMark(ctx, cx, cy, rc * 1.45)

  // particles
  const done = []
  for (const p of st.particles) {
    p.t += reduce ? 10 : dt
    const gateKey = p.guardOff ? 'ALLOW' : gateOf(p.decision)
    const ag = GATES[gateKey].angle
    const color = p.guardOff ? COLORS.BLOCK : COLORS[p.decision] || COLORS.ALLOW
    let x, y
    if (p.t < T1) {
      const k = ease(p.t / T1)
      const r = R + (rk - R) * k
      ;[x, y] = polar(cx, cy, r, p.a0)
    } else if (p.t < T1 + T2) {
      if (!p.checked && !p.guardOff) {
        p.checked = true
        st.checkFlash = 1
        st.checkColor = color
      }
      const k = ease((p.t - T1) / T2)
      // rotate around the core from entry angle to exit angle (through the side)
      let delta = ag - p.a0
      while (delta > Math.PI) delta -= 2 * Math.PI
      while (delta < -Math.PI) delta += 2 * Math.PI
      ;[x, y] = polar(cx, cy, rk, p.a0 + delta * k)
    } else if (p.t < T1 + T2 + T3) {
      const k = ease((p.t - T1 - T2) / T3)
      ;[x, y] = polar(cx, cy, rk + (rg - rk) * k, ag)
    } else {
      if (!p.landed) {
        p.landed = true
        st.gateFlash[gateKey] = 1
        if (p.decision === 'BLOCK' || p.guardOff) {
          const [gx, gy] = polar(cx, cy, rg, ag)
          for (let i = 0; i < 9; i++) {
            const a = ag + (Math.random() - 0.5) * 2.2
            const v = 40 + Math.random() * 70
            st.shards.push({ x: gx, y: gy, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, color })
          }
        }
      }
      p.fade = (p.fade ?? 1) - dt * 2.5
      ;[x, y] = polar(cx, cy, rg + (1 - Math.max(0, p.fade)) * 16, ag)
      if (p.fade <= 0) done.push(p)
    }
    p.trail.push([x, y])
    if (p.trail.length > 14) p.trail.shift()
    const alpha = p.fade != null ? Math.max(0, p.fade) : 1
    // trail
    for (let i = 1; i < p.trail.length; i++) {
      ctx.strokeStyle = hexA(color, (i / p.trail.length) * 0.55 * alpha)
      ctx.lineWidth = 2
      ctx.beginPath()
      ctx.moveTo(p.trail[i - 1][0], p.trail[i - 1][1])
      ctx.lineTo(p.trail[i][0], p.trail[i][1])
      ctx.stroke()
    }
    ctx.fillStyle = hexA(color, alpha)
    ctx.shadowColor = color
    ctx.shadowBlur = 12
    ctx.beginPath()
    ctx.arc(x, y, 3.4, 0, Math.PI * 2)
    ctx.fill()
    ctx.shadowBlur = 0
  }
  st.particles = st.particles.filter((p) => !done.includes(p))

  // shards from blocked calls
  for (const s of st.shards) {
    s.life -= dt * 1.8
    s.x += s.vx * dt
    s.y += s.vy * dt
    s.vx *= 0.94
    s.vy *= 0.94
    ctx.fillStyle = hexA(s.color, Math.max(0, s.life))
    ctx.fillRect(s.x - 1.2, s.y - 1.2, 2.4, 2.4)
  }
  st.shards = st.shards.filter((s) => s.life > 0)
}

let markPaths // built on first draw: Path2D only exists in the browser

/** The logo, `size` px square, centred on (cx, cy). */
function drawMark(ctx, cx, cy, size) {
  markPaths ||= [BAND_OUTER, BAND_INNER, SPARK].map((d) => new Path2D(d))
  const [outer, inner, spark] = markPaths
  const { x, y, size: box } = MARK_BOX
  ctx.save()
  ctx.translate(cx - size / 2, cy - size / 2)
  ctx.scale(size / box, size / box)
  ctx.translate(-x, -y)
  const fill = (path, from, to, stops) => {
    const g = ctx.createLinearGradient(...from, ...to)
    stops.forEach((c, i) => g.addColorStop(i / (stops.length - 1), c))
    ctx.fillStyle = g
    ctx.fill(path)
  }
  fill(outer, [190, 110], [960, 960], ['#F5F2FF', '#B9A2FD', '#7C4DEB'])
  fill(inner, [800, 330], [420, 1150], ['#C9B8FF', '#8B5CF6', '#5B30C9'])
  ctx.fillStyle = '#FFFFFF'
  ctx.shadowColor = '#A78BFA'
  ctx.shadowBlur = 14
  ctx.fill(spark)
  ctx.restore()
}

function hexA(hex, a) {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${Math.max(0, Math.min(1, a))})`
}
