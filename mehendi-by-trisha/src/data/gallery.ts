/**
 * ─────────────────────────────────────────────
 *  GALLERY — every portfolio photo lives here
 * ─────────────────────────────────────────────
 *
 * To ADD a photo:
 *   1. Put the original in `raw-photos/` named after its slug,
 *      e.g. `raw-photos/bridal-rose-palm.jpg`
 *   2. Run `npm run images`
 *   3. Add an entry below with that slug.
 *
 * To REMOVE a photo: delete its entry below (the files in
 * public/images/work can be deleted too).
 *
 * `categories` — any of: 'bridal' | 'arabic' | 'traditional' | 'minimal' | 'festive'.
 *   Leave it empty ([]) if unsure: the photo still shows under "All Work".
 *   A filter button only appears once at least one photo uses that category.
 *
 * `focus` — which part of the photo to keep when a layout has to crop it
 *   (CSS object-position, e.g. 'center 30%'). The gallery and lightbox
 *   always show the full, uncropped photo.
 */
import manifest from './image-manifest.json'

export type Category = 'bridal' | 'arabic' | 'traditional' | 'minimal' | 'festive'

export const CATEGORY_LABELS: Record<'all' | Category, string> = {
  all: 'All Work',
  bridal: 'Bridal',
  arabic: 'Arabic',
  traditional: 'Traditional',
  minimal: 'Minimalist',
  festive: 'Festive',
}

export interface GalleryItem {
  slug: string
  title: string
  alt: string
  caption?: string
  categories: Category[]
  focus?: string
}

export const GALLERY: GalleryItem[] = [
  {
    slug: 'bridal-full-arm-geometric',
    title: 'The Heirloom Arm',
    alt: 'Full-length bridal mehendi from fingertips to elbow with geometric lattice, mandala florals, paisleys and swirl panels',
    caption: 'Fingertip to elbow — lattice, mandala florals and bold swirl panels.',
    categories: ['bridal'],
    focus: 'center 40%',
  },
  {
    slug: 'bridal-feet-lotus-motif',
    title: 'Bridal Feet',
    alt: 'Bridal feet mehendi with a lotus motif on each foot, intricate toes and a fine border, on purple embroidered fabric',
    caption: 'Lotus motifs and intricate toes to complete the bridal look.',
    categories: ['bridal'],
    focus: 'center 45%',
  },
  {
    slug: 'bridal-peacock-elephant-palm',
    title: 'The Royal Peacock',
    alt: 'Bridal mehendi on a palm with a peacock, hanging jhumka strings, an elephant and lotus wrist border, and lotus-tipped fingers',
    caption: 'A full bridal palm — peacock, elephants, lotus panels and latticed fingers.',
    categories: ['bridal'],
    focus: 'center 45%',
  },
  {
    slug: 'arabic-floral-shaded-palm',
    title: 'Golden Bloom',
    alt: 'Arabic-style shaded floral mehendi flowing diagonally across a palm onto the fingers',
    caption: 'Shaded lotus blooms flowing from wrist to fingertip.',
    categories: ['arabic'],
    focus: 'center 40%',
  },
  {
    slug: 'bridal-initials-back-hands',
    title: 'Two Hands, One Story',
    alt: 'Back-hand bridal mehendi on both hands with mandalas, one holding a lotus and one the initials A G, with leaf vines and jhumkas on the fingers',
    caption: 'Matching back hands with a hidden pair of initials.',
    categories: ['bridal'],
    focus: 'center 40%',
  },
  {
    slug: 'floral-trail-garden-palm',
    title: 'Garden Trail',
    alt: 'Floral mehendi trail across a palm and wrist with roses, beaded strings and a geometric finger pattern, photographed in a garden',
    caption: 'Roses, beads and geometry — photographed in the garden.',
    categories: ['arabic'],
    focus: 'center 45%',
  },
  {
    slug: 'minimal-lotus-back-hand',
    title: 'Little Lotus',
    alt: 'Minimal bold lotus mehendi motif on the back of a hand, freshly applied',
    caption: 'One bold lotus — simple, striking, quick to apply.',
    categories: ['minimal'],
    focus: 'center 60%',
  },
  {
    slug: 'bridal-peacock-jhumka-palm',
    title: 'Peacock & Jhumkas',
    alt: 'Mehendi on a palm with a peacock, a crown at the wrist, hanging jhumka strings, lattice work and floral finger motifs',
    caption: 'A peacock framed by jhumka strings and lattice.',
    categories: ['bridal'],
    focus: 'center 40%',
  },
  {
    slug: 'lotus-mandala-palm',
    title: 'Lotus Mandala',
    alt: 'Circular mandala mehendi with a lotus at its centre on the palm, a lotus wrist cuff and swirl motifs on the fingers',
    caption: 'A lotus at the heart of a mandala, with a matching wrist cuff.',
    categories: ['traditional'],
    focus: 'center 35%',
  },
  {
    slug: 'intricate-full-palm',
    title: 'Fine Detail',
    alt: 'Densely detailed palm mehendi with roses, netting, beaded arcs and paisleys, fingertips dipped in henna',
    caption: 'Netting, roses and beaded arcs in close detail.',
    categories: [],
    focus: 'center 40%',
  },
  {
    slug: 'floral-vine-palm',
    title: 'Climbing Vine',
    alt: 'Mehendi on a palm with a floral cluster at the wrist, a curling vine across the palm and ring motifs on each finger',
    caption: 'A soft vine climbing towards the fingers.',
    categories: [],
    focus: 'center 55%',
  },
  {
    slug: 'minimal-lotus-back-hand-2',
    title: 'Little Lotus, Again',
    alt: 'Minimal lotus mehendi on the back of a hand with simple ring bands on the fingers',
    caption: 'The same lotus, finished with simple finger bands.',
    categories: ['minimal'],
    focus: 'center 35%',
  },
  {
    slug: 'lotus-mandala-both-palms',
    title: 'Twin Lotus Mandalas',
    alt: 'Matching lotus mandala mehendi on both palms with lotus wrist cuffs and swirl motifs on every finger',
    caption: 'Matching lotus mandalas with lotus wrist cuffs.',
    categories: ['traditional'],
    focus: 'center 40%',
  },
  {
    slug: 'stain-deep-lotus-palm',
    title: 'Deep Stain',
    alt: 'Deep maroon henna stain on a palm with a scalloped floral half-hand design, a lotus and ring bands on the fingers',
    caption: 'The rich, deep stain after the paste comes off.',
    categories: ['traditional'],
    focus: 'center 45%',
  },
  {
    slug: 'arabic-paisley-palm',
    title: 'Paisley Trail',
    alt: 'Arabic-style mehendi trail of paisleys, leaves and small flowers across a palm',
    caption: 'Bold paisleys and leaves flowing across the palm.',
    categories: ['arabic'],
    focus: 'center 40%',
  },
  {
    slug: 'minimal-rose-palm',
    title: 'Rose Sprigs',
    alt: 'Minimal mehendi with a central floral motif on the palm and a rose with leaves on each finger',
    caption: 'A central bloom with a rose on every finger.',
    categories: ['minimal'],
    focus: 'center 45%',
  },
  {
    slug: 'minimal-back-hands-jewel',
    title: 'Jewel Lines',
    alt: 'Minimal back-hand mehendi on both hands with a jewellery-style scalloped line, a medallion and finger rings',
    caption: 'Jewellery-inspired lines — light, quick and elegant.',
    categories: ['minimal'],
    focus: 'center 45%',
  },
  {
    slug: 'minimal-kids-back-hand-vine',
    title: 'Little Vines',
    alt: 'Minimal mehendi on a child’s back hand with two rose clusters, leafy vines and beaded strings',
    caption: 'Simple, pretty vines — perfect for little hands.',
    categories: ['minimal'],
    focus: 'center 40%',
  },
]

/** Non-gallery photos used elsewhere on the site. */
export const CONES_SLUG = 'henna-cones'
export const HERO_SLUG = 'bridal-feet-lotus-motif'

/* ─────────── helpers (no need to edit below) ─────────── */

interface ManifestEntry {
  width: number
  height: number
  sizes: number[]
  lqip: string
}
const images = manifest as Record<string, ManifestEntry>

export function getImage(slug: string) {
  const entry = images[slug]
  if (!entry) throw new Error(`Image "${slug}" not found. Put it in raw-photos/ and run "npm run images".`)
  const base = import.meta.env.BASE_URL
  const url = (w: number) => `${base}images/work/${slug}-${w}.webp`
  const largest = entry.sizes[entry.sizes.length - 1]
  return {
    ...entry,
    src: url(entry.sizes.includes(960) ? 960 : largest),
    large: url(largest),
    srcSet: entry.sizes.map((w) => `${url(w)} ${w}w`).join(', '),
  }
}

export const ACTIVE_CATEGORIES = (Object.keys(CATEGORY_LABELS) as ('all' | Category)[]).filter(
  (c) => c === 'all' || GALLERY.some((g) => g.categories.includes(c)),
)

export function findItem(slug: string) {
  return GALLERY.find((g) => g.slug === slug)
}
