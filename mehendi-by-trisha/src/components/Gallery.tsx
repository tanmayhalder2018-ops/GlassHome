import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, m } from 'framer-motion'
import { Plus } from 'lucide-react'
import { GALLERY, ACTIVE_CATEGORIES, CATEGORY_LABELS, type Category } from '../data/gallery'
import { Img } from './Img'
import { Reveal, RevealText, ease } from './Reveal'
import { useLightbox } from './Lightbox'

type Filter = 'all' | Category

/** 2 columns on phones, 3 on tablets and laptops, 4 on wide screens. */
function useColumns() {
  const get = () => (typeof window === 'undefined' ? 2 : window.innerWidth >= 1280 ? 4 : window.innerWidth >= 720 ? 3 : 2)
  const [cols, setCols] = useState(get)
  useEffect(() => {
    const on = () => setCols(get())
    window.addEventListener('resize', on)
    return () => window.removeEventListener('resize', on)
  }, [])
  return cols
}

/** "Selected Work": filter tabs, a balanced masonry grid and the lightbox. */
export function Gallery() {
  const [filter, setFilter] = useState<Filter>('all')
  const [expanded, setExpanded] = useState(false)
  const { open } = useLightbox()
  const cols = useColumns()
  const items = useMemo(() => (filter === 'all' ? GALLERY : GALLERY.filter((g) => g.categories.includes(filter))), [filter])
  // Keep the page short: show a preview first, the rest on request.
  const preview = cols === 2 ? 6 : cols * 3
  const limited = !expanded && items.length > preview
  const shown = limited ? items.slice(0, preview) : items
  const columns = Array.from({ length: Math.min(cols, shown.length) }, (_, c) => shown.map((g, i) => ({ g, i })).filter(({ i }) => i % cols === c))

  return (
    <section id="portfolio" className="section portfolio" aria-labelledby="portfolio-title">
      <div className="container">
        <header className="portfolio__head">
          <div>
            <Reveal>
              <p className="eyebrow">Portfolio</p>
            </Reveal>
            <h2 id="portfolio-title" className="section-title">
              <RevealText text="Selected" /> <RevealText text="Work" className="italic" delay={0.1} />
            </h2>
          </div>
          <div className="filters" role="group" aria-label="Filter the portfolio by style">
            {ACTIVE_CATEGORIES.map((c) => (
              <button
                key={c}
                className={`filter ${filter === c ? 'is-active' : ''}`}
                aria-pressed={filter === c}
                onClick={() => {
                  setFilter(c)
                  setExpanded(false)
                }}
              >
                {filter === c && <m.span layoutId="filter-pill" className="filter__pill" transition={{ duration: 0.45, ease }} />}
                <span className="filter__label">{c === 'all' ? 'All' : CATEGORY_LABELS[c]}</span>
              </button>
            ))}
          </div>
        </header>

        <p className="visually-hidden" aria-live="polite">
          Showing {shown.length} of {items.length} designs in {CATEGORY_LABELS[filter]}.
        </p>

        <AnimatePresence mode="wait">
          <m.div
            key={filter + String(expanded)}
            className={`masonry masonry--${columns.length}`}
            initial="hidden"
            animate="show"
            exit={{ opacity: 0, transition: { duration: 0.2 } }}
            variants={{ show: { transition: { staggerChildren: 0.05 } } }}
          >
            {columns.map((col, c) => (
              <ul className="masonry__col" key={c}>
                {col.map(({ g, i }) => (
                  <m.li
                    key={g.slug}
                    variants={{ hidden: { opacity: 0, y: 24 }, show: { opacity: 1, y: 0, transition: { duration: 0.7, ease } } }}
                  >
                    <button className="tile" onClick={() => open(items, i)} aria-label={`View “${g.title}” full screen`}>
                      <Img slug={g.slug} alt={g.alt} fit="natural" sizes="(min-width: 1280px) 23vw, (min-width: 720px) 31vw, 46vw" />
                      <span className="tile__caption" aria-hidden="true">
                        <span className="tile__title">{g.title}</span>
                        {g.categories[0] && <span className="tile__tag">{CATEGORY_LABELS[g.categories[0]]}</span>}
                      </span>
                    </button>
                  </m.li>
                ))}
              </ul>
            ))}
          </m.div>
        </AnimatePresence>

        {limited && (
          <div className="portfolio__more">
            <button className="btn btn--outline" onClick={() => setExpanded(true)}>
              <Plus size={16} strokeWidth={1.6} />
              <span>View all {items.length} designs</span>
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
