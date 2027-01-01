import { useRef } from 'react'
import { m, useScroll, useTransform, useReducedMotion } from 'framer-motion'
import { ArrowDown } from 'lucide-react'
import { Img } from './Img'
import { Button } from './Button'
import { Kolka } from './Botanical'
import { ease } from './Reveal'
import { HERO_SLUG } from '../data/gallery'
import { BUSINESS } from '../config/site'
import { Portrait } from './Portrait'

const line = (delay: number) => ({
  initial: { y: '105%' },
  animate: { y: '0%' },
  transition: { duration: 1.1, ease, delay },
})

/** Full-width bridal photo with a Deep Henna Brown gradient behind the text. */
export function Hero() {
  const ref = useRef<HTMLElement>(null)
  const reduce = useReducedMotion()
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end start'] })
  const imgY = useTransform(scrollYProgress, [0, 1], ['0%', reduce ? '0%' : '14%'])

  return (
    <section id="home" ref={ref} className="hero" aria-labelledby="hero-title">
      <m.div className="hero__media" style={{ y: imgY }}>
        <m.div
          className="hero__zoom"
          initial={{ scale: reduce ? 1 : 1.12 }}
          animate={{ scale: 1 }}
          transition={{ duration: 2.6, ease }}
        >
          <Img
            slug={HERO_SLUG}
            alt="Bridal feet mehendi by Trisha: lotus motifs and intricate toes on purple embroidered fabric"
            sizes="(min-width: 960px) 62vw, 100vw"
            focus="center 50%"
            priority
          />
        </m.div>
      </m.div>
      <div className="hero__overlay" aria-hidden="true" />
      <Kolka className="hero__kolka" delay={0.8} />

      <div className="container hero__inner">
        <div className="hero__copy">
          <h1 id="hero-title" className="hero__title">
            <m.span className="hero__kicker" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 1, delay: 0.2 }}>
              {BUSINESS.title} in {BUSINESS.locality}
            </m.span>
            <span className="line-mask"><m.span {...line(0.3)}>Timeless Artistry</m.span></span>
            <span className="line-mask"><m.span {...line(0.42)}>for Your <em>Special Day</em></m.span></span>
          </h1>

          <m.p className="hero__lede" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 1, ease, delay: 0.7 }}>
            Delicate, bespoke bridal henna — drawn by hand with natural, organic paste, and brought to your home or venue
            across North 24 Parganas, Nadia and Kolkata.
          </m.p>

          <m.div className="hero__ctas" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 1, ease, delay: 0.85 }}>
            <Button href="#booking">Book Your Date</Button>
            <a href="#portfolio" className="hero__link">
              View the portfolio <ArrowDown size={15} strokeWidth={1.6} />
            </a>
          </m.div>

          <m.div className="hero__artist" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 1, delay: 1.1 }}>
            <Portrait className="hero__artist-img" focus="47% 30%" />
            <span>
              <strong>Trisha</strong>
              <span>{BUSINESS.title} · {BUSINESS.locality}</span>
            </span>
          </m.div>
        </div>
      </div>
    </section>
  )
}
