import type { ComponentType, SVGProps } from 'react'
import type { Intent } from './api'
import { BedIcon, BookIcon, BriefcaseIcon, ScaleIcon, SparkIcon } from './components/Icons'

/** Colour and icon for each domain. Class names are written out in full so Tailwind sees them. */
export const DOMAIN_STYLE: Record<
  Intent,
  { Icon: ComponentType<SVGProps<SVGSVGElement>>; text: string; tile: string; dot: string; ring: string }
> = {
  academics: {
    Icon: BookIcon,
    text: 'text-indigo-700',
    tile: 'bg-indigo-50 text-indigo-700',
    dot: 'bg-indigo-500',
    ring: 'hover:border-indigo-300',
  },
  hostel: {
    Icon: BedIcon,
    text: 'text-amber-700',
    tile: 'bg-amber-50 text-amber-700',
    dot: 'bg-amber-500',
    ring: 'hover:border-amber-300',
  },
  placements: {
    Icon: BriefcaseIcon,
    text: 'text-emerald-700',
    tile: 'bg-emerald-50 text-emerald-700',
    dot: 'bg-emerald-500',
    ring: 'hover:border-emerald-300',
  },
  policy: {
    Icon: ScaleIcon,
    text: 'text-rose-700',
    tile: 'bg-rose-50 text-rose-700',
    dot: 'bg-rose-500',
    ring: 'hover:border-rose-300',
  },
  other: {
    Icon: SparkIcon,
    text: 'text-muted',
    tile: 'bg-stone-100 text-muted',
    dot: 'bg-stone-400',
    ring: 'hover:border-stone-300',
  },
}
