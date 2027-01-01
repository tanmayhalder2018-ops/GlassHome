import { Check, ArrowRight } from 'lucide-react'
import { PACKAGES } from '../data/packages'
import { Img } from './Img'
import { Reveal, RevealText } from './Reveal'

/** Tell the booking form which package was chosen (the form listens for this event). */
export function choosePackage(name: string) {
  window.dispatchEvent(new CustomEvent('choose-service', { detail: name }))
}

export function Packages() {
  return (
    <section id="packages" className="section packages" aria-labelledby="packages-title">
      <div className="container">
        <header className="section-head section-head--center">
          <Reveal>
            <p className="eyebrow">Packages</p>
          </Reveal>
          <h2 id="packages-title" className="section-title">
            <RevealText text="Crafted for" /> <RevealText text="every celebration" className="italic" delay={0.1} />
          </h2>
          <Reveal delay={0.1}>
            <p className="section-intro">Every package is tailored to you — pricing is shared on enquiry.</p>
          </Reveal>
        </header>

        <ul className="packages__grid">
          {PACKAGES.map((p, i) => (
            <Reveal as="li" key={p.id} delay={i * 0.1} className={`package ${p.tag ? 'package--featured' : ''}`}>
              <div className="package__media">
                <Img slug={p.image} alt="" sizes="(min-width: 960px) 30vw, 90vw" focus="center 40%" />
                {p.tag && <span className="package__tag">{p.tag}</span>}
              </div>
              <div className="package__body">
                <span className="package__num">0{i + 1}</span>
                <h3>{p.name}</h3>
                <p className="package__tagline">{p.tagline}</p>
                <ul className="package__list">
                  {p.bullets.map((b) => (
                    <li key={b}>
                      <Check size={15} strokeWidth={1.8} aria-hidden="true" /> {b}
                    </li>
                  ))}
                </ul>
                <a className="package__cta" href="#booking" onClick={() => choosePackage(p.name)}>
                  Book Now <ArrowRight size={16} strokeWidth={1.6} />
                </a>
              </div>
            </Reveal>
          ))}
        </ul>
        <p className="packages__hint" aria-hidden="true">Swipe to see all packages →</p>
      </div>
    </section>
  )
}
