import { useEffect, useState } from 'react'
import { AnimatePresence, m } from 'framer-motion'
import { Menu, X } from 'lucide-react'
import { NAV_LINKS, whatsappLink, BUSINESS } from '../config/site'
import { WhatsAppIcon } from './BrandIcons'
import { ease } from './Reveal'

export function Wordmark({ light = false }: { light?: boolean }) {
  return (
    <span className={`wordmark ${light ? 'wordmark--light' : ''}`}>
      <span className="wordmark__main">The Henna Atelier</span>
      <span className="wordmark__by">by Trisha</span>
    </span>
  )
}

export function Navbar() {
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState('home')

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  // Highlight the section currently in view (booking counts as Contact).
  useEffect(() => {
    const map: Record<string, string> = { booking: 'contact', about: 'portfolio', areas: 'packages', faq: 'packages' }
    const ids = [...NAV_LINKS.map((l) => l.id), ...Object.keys(map)]
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(map[e.target.id] ?? e.target.id)
      },
      { rootMargin: '-45% 0px -50% 0px' },
    )
    ids.forEach((id) => {
      const el = document.getElementById(id)
      if (el) io.observe(el)
    })
    return () => io.disconnect()
  }, [])

  useEffect(() => {
    document.body.classList.toggle('no-scroll', open)
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  // Over the dark hero the bar is light-on-dark until the page scrolls.
  const onHero = !scrolled && !open
  return (
    <header className={`nav ${scrolled ? 'nav--scrolled' : ''} ${open ? 'nav--open' : ''} ${onHero ? 'nav--hero' : ''}`}>
      <div className="nav__inner container">
        <a href="#home" className="nav__brand" aria-label={`${BUSINESS.fullName} — back to top`} onClick={() => setOpen(false)}>
          <Wordmark light={onHero} />
        </a>

        <nav className="nav__links" aria-label="Main">
          {NAV_LINKS.map((l) => (
            <a key={l.id} href={`#${l.id}`} className={active === l.id ? 'is-active' : ''} aria-current={active === l.id ? 'true' : undefined}>
              {l.label}
            </a>
          ))}
        </nav>

        <a href="#booking" className="nav__cta btn btn--sm">
          <span>Book Now</span>
        </a>

        <button
          className="nav__toggle"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          aria-controls="mobile-menu"
          onClick={() => setOpen((o) => !o)}
        >
          {open ? <X size={24} strokeWidth={1.5} /> : <Menu size={24} strokeWidth={1.5} />}
        </button>
      </div>

      <AnimatePresence>
        {open && (
          <m.div
            id="mobile-menu"
            className="mobile-menu"
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.35, ease }}
          >
            <nav aria-label="Mobile">
              {NAV_LINKS.map((l, i) => (
                <m.a
                  key={l.id}
                  href={`#${l.id}`}
                  onClick={() => setOpen(false)}
                  className={active === l.id ? 'is-active' : ''}
                  initial={{ opacity: 0, x: -14 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.06 + i * 0.05, duration: 0.5, ease }}
                >
                  {l.label}
                </m.a>
              ))}
            </nav>
            <div className="mobile-menu__foot">
              <a href="#booking" className="btn" onClick={() => setOpen(false)}>
                <span>Book Your Date</span>
              </a>
              <a href={whatsappLink()} className="btn btn--outline" target="_blank" rel="noopener noreferrer">
                <WhatsAppIcon size={18} />
                <span>WhatsApp Trisha</span>
              </a>
            </div>
          </m.div>
        )}
      </AnimatePresence>
    </header>
  )
}
