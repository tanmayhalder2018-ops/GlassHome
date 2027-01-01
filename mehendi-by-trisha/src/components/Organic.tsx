import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, m, useInView, useReducedMotion } from 'framer-motion'
import { PROMISES, STAIN_JOURNEY } from '../data/organic'
import { Img } from './Img'
import { Reveal, RevealText, ease } from './Reveal'
import { Kolka } from './Botanical'

/* Thin-line minimalist icons (1.2px strokes, no fills). */
function PromiseIcon({ name }: { name: string }) {
  const common = { width: 40, height: 40, viewBox: '0 0 40 40', fill: 'none', stroke: 'currentColor', strokeWidth: 1.2, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true }
  if (name === 'leaf')
    return (
      <svg {...common}>
        <path d="M20 36 C 20 26, 20 18, 20 6" />
        <path d="M20 34 C 8 30, 6 16, 20 5 C 34 16, 32 30, 20 34 Z" />
        <path d="M20 16 L 14 12 M20 22 L 27 17 M20 28 L 13 23" />
      </svg>
    )
  if (name === 'drop')
    return (
      <svg {...common}>
        <path d="M20 5 C 20 5, 9 18, 9 25 A 11 11 0 0 0 31 25 C 31 18, 20 5, 20 5 Z" />
        <path d="M15 26 A 5.5 5.5 0 0 0 20 31" />
        <circle cx="20" cy="25" r="11" opacity="0.001" />
      </svg>
    )
  return (
    <svg {...common}>
      <path d="M6 9 C 11 7, 16 7, 20 10 C 24 7, 29 7, 34 9 L 34 31 C 29 29, 24 29, 20 32 C 16 29, 11 29, 6 31 Z" />
      <path d="M20 10 L 20 32" />
      <path d="M10 14 C 12 13, 14 13, 16 14 M10 19 C 12 18, 14 18, 16 19 M24 14 C 26 13, 28 13, 30 14" />
      <path d="M27 18 C 25 20, 25 22, 27 24 C 29 22, 29 20, 27 18 Z" />
    </svg>
  )
}

/** The Organic Promise — three promises, then the stain journey on the same design. */
export function Organic() {
  const reduce = useReducedMotion()
  const [step, setStep] = useState(0)
  const [paused, setPaused] = useState(false)
  const stageRef = useRef<HTMLDivElement>(null)
  const inView = useInView(stageRef, { amount: 0.4 })

  // Auto-advance while visible; stops for reduced motion or once the visitor picks a step.
  useEffect(() => {
    if (reduce || paused || !inView) return
    const t = window.setTimeout(() => setStep((s) => (s + 1) % STAIN_JOURNEY.length), 3200)
    return () => window.clearTimeout(t)
  }, [step, paused, inView, reduce])

  const current = STAIN_JOURNEY[step]
  return (
    <section id="organic" className="section organic" aria-labelledby="organic-title">
      <Kolka className="organic__kolka organic__kolka--tl" />
      <Kolka className="organic__kolka organic__kolka--br" />
      <div className="container">
        <header className="section-head section-head--center">
          <Reveal>
            <p className="eyebrow">Organic Henna</p>
          </Reveal>
          <h2 id="organic-title" className="section-title">
            <RevealText text="The Organic" /> <RevealText text="Promise" className="italic" delay={0.1} />
          </h2>
        </header>

        <ul className="promises">
          {PROMISES.map((p, i) => (
            <Reveal as="li" key={p.title} delay={i * 0.1} className="promise">
              <span className="promise__icon"><PromiseIcon name={p.icon} /></span>
              <h3>{p.title}</h3>
              <p>{p.text}</p>
            </Reveal>
          ))}
        </ul>

        <Reveal className="journey" delay={0.1}>
          <div className="journey__intro">
            <p className="eyebrow">The stain journey</p>
            <h3 className="journey__title">From paste to a deep, rich stain</h3>
            <p className="journey__text">One design, photographed at every stage. Tap a step to see it.</p>
            <ol className="journey__steps" role="tablist" aria-label="Stages of the henna stain">
              {STAIN_JOURNEY.map((s, i) => (
                <li key={s.slug}>
                  <button
                    role="tab"
                    aria-selected={step === i}
                    aria-controls="journey-stage"
                    className={`journey__step ${step === i ? 'is-active' : ''}`}
                    onClick={() => {
                      setStep(i)
                      setPaused(true)
                    }}
                  >
                    <span className="journey__num">0{i + 1}</span>
                    <span className="journey__label">
                      <strong>{s.label}</strong>
                      <span>{s.text}</span>
                    </span>
                    {step === i && !paused && !reduce && (
                      <m.span className="journey__progress" initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 3.2, ease: 'linear' }} />
                    )}
                  </button>
                </li>
              ))}
            </ol>
          </div>
          <div className="journey__stage" id="journey-stage" role="tabpanel" ref={stageRef}>
            <AnimatePresence initial={false}>
              <m.div
                key={current.slug}
                className="journey__img"
                initial={{ opacity: 0, scale: 1.04 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.9, ease }}
              >
                <Img slug={current.slug} alt={`${current.label}: ${current.text}`} sizes="(min-width: 960px) 40vw, 90vw" focus="center 48%" />
              </m.div>
            </AnimatePresence>
            <span className="journey__badge">{current.label}</span>
          </div>
        </Reveal>
      </div>
    </section>
  )
}
