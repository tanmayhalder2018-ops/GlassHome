/**
 * ─────────────────────────────────────────────
 *  PACKAGES — edit names, images and bullets here
 * ─────────────────────────────────────────────
 * No prices are shown: pricing is shared on enquiry.
 * The bullet points describe what each package is for; adjust them to
 * exactly what Trisha offers.
 */
export interface Package {
  id: string
  name: string
  tagline: string
  image: string
  bullets: string[]
  /** Small label on the card, e.g. "Full bridal". */
  tag?: string
}

export const PACKAGES: Package[] = [
  {
    id: 'intimate-bridal',
    name: 'The Intimate Bridal',
    tagline: 'For small weddings, registry ceremonies and close-family celebrations.',
    image: 'bridal-peacock-jhumka-palm',
    bullets: [
      'Elegant bridal design for both hands',
      'A personal touch — initials or a favourite motif',
      'Home or venue visit',
    ],
  },
  {
    id: 'heirloom-bridal',
    name: 'The Heirloom Bridal',
    tagline: 'The full bridal story, drawn in rich, intricate detail.',
    image: 'bridal-full-arm-geometric-2',
    tag: 'Full bridal',
    bullets: [
      'Detailed designs for hands, arms and feet',
      'Storytelling motifs — peacocks, lotuses, names & initials',
      'Designed with you before the day',
    ],
  },
  {
    id: 'sangeet',
    name: 'Sangeet & Celebrations',
    tagline: 'Pretty, quick designs for family, friends and guests.',
    image: 'floral-vine-palm',
    bullets: [
      'Arabic, minimalist and festive styles',
      'Group bookings for families and guests',
      'Ideal for sangeet, mehendi night and festivals',
    ],
  },
]

/** Options for the booking form's "Service Type" field. */
export const SERVICE_TYPES = [
  ...PACKAGES.map((p) => p.name),
  'Engagement Mehendi',
  'Arabic / Minimalist Mehendi',
  'Festival Mehendi',
  'Other / Not sure yet',
]
