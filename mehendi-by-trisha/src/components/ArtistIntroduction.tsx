import { MapPin } from 'lucide-react'
import { Reveal, RevealText } from './Reveal'
import { BUSINESS } from '../config/site'
import { Portrait } from './Portrait'
import { Kolka } from './Botanical'

/**
 * MEET TRISHA — edit the text below freely.
 * (Title and location come from src/config/site.ts → BUSINESS.)
 */
export function ArtistIntroduction() {
  return (
    <section id="about" className="section about" aria-labelledby="about-title">
      <Kolka className="about__kolka" />
      <div className="container about__grid">
        <Reveal className="about__portrait">
          <Portrait focus="50% 24%" />
        </Reveal>
        <div className="about__copy">
          <Reveal>
            <p className="eyebrow">The Artist</p>
          </Reveal>
          <h2 id="about-title" className="section-title">
            <RevealText text="Meet" /> <RevealText text="Trisha" className="italic" delay={0.1} />
          </h2>
          <Reveal delay={0.1}>
            <p className="about__lead">Welcome to The Henna Atelier, where creativity meets tradition.</p>
            <p className="about__text">
              Specialising in bridal and custom mehendi artistry, Trisha creates beautiful henna designs inspired by
              elegance, intricate details, and individual preferences. Every design is a unique expression of art, created
              to make your special moments even more memorable.
            </p>
            <p className="about__place">
              <MapPin size={15} strokeWidth={1.5} /> Based in {BUSINESS.locality}, {BUSINESS.region} ·{' '}
              <a href="#areas">home &amp; venue visits</a>
            </p>
          </Reveal>
        </div>
      </div>
    </section>
  )
}
