/**
 * THE ORGANIC PROMISE — texts for the three promises and the stain journey.
 * These are claims about Trisha's henna: keep them exactly true.
 */
export const PROMISES = [
  {
    icon: 'leaf',
    title: '100% Organic Henna',
    text: 'Natural, organic henna paste for every design.',
  },
  {
    icon: 'drop',
    title: 'Deep Rich Stain',
    text: 'Fresh paste that deepens from bright orange to a rich, dark colour.',
  },
  {
    icon: 'story',
    title: 'Bespoke Stories',
    text: 'Every design is drawn around you — your names, motifs and moments.',
  },
] as const

/** The same design photographed at three stages (slugs from the image manifest). */
export const STAIN_JOURNEY = [
  { slug: 'paste-lotus-palm', label: 'The paste', text: 'Fresh henna paste, applied by hand.' },
  { slug: 'stain-reveal-lotus-palm', label: 'The reveal', text: 'The paste comes off to a bright stain.' },
  { slug: 'stain-deep-lotus-palm', label: 'The deep stain', text: 'The colour deepens into a rich maroon.' },
] as const
