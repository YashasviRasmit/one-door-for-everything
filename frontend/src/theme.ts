import type { ComponentType, SVGProps } from 'react'
import type { Intent } from './api'
import { BedIcon, BookIcon, BriefcaseIcon, ScaleIcon, SparkIcon } from './components/Icons'

/**
 * Pastel and icon for each domain: the only colour in the interface besides the not-found state.
 * Class names are written out in full so Tailwind sees them.
 */
export const DOMAIN_STYLE: Record<
  Intent,
  { Icon: ComponentType<SVGProps<SVGSVGElement>>; text: string; tile: string; dot: string; ring: string }
> = {
  academics: {
    Icon: BookIcon,
    text: 'text-pale-blue-ink',
    tile: 'bg-pale-blue text-pale-blue-ink',
    dot: 'bg-pale-blue-ink',
    ring: 'hover:border-pale-blue-ink/30',
  },
  hostel: {
    Icon: BedIcon,
    text: 'text-pale-yellow-ink',
    tile: 'bg-pale-yellow text-pale-yellow-ink',
    dot: 'bg-pale-yellow-ink',
    ring: 'hover:border-pale-yellow-ink/30',
  },
  placements: {
    Icon: BriefcaseIcon,
    text: 'text-pale-green-ink',
    tile: 'bg-pale-green text-pale-green-ink',
    dot: 'bg-pale-green-ink',
    ring: 'hover:border-pale-green-ink/30',
  },
  policy: {
    Icon: ScaleIcon,
    text: 'text-pale-red-ink',
    tile: 'bg-pale-red text-pale-red-ink',
    dot: 'bg-pale-red-ink',
    ring: 'hover:border-pale-red-ink/30',
  },
  other: {
    Icon: SparkIcon,
    text: 'text-muted',
    tile: 'bg-accent-soft text-muted',
    dot: 'bg-muted',
    ring: 'hover:border-muted/40',
  },
}
