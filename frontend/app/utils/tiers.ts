export interface Tier {
  name: string
  min: number
  color: string
  pips: number
}

export const TIERS: Tier[] = [
  { name: 'Squire', min: 0, color: '#8d8d8d', pips: 1 },
  { name: 'Warden', min: 20, color: '#6fae6a', pips: 2 },
  { name: 'Vanguard', min: 60, color: '#4f8fd6', pips: 3 },
  { name: 'Champion', min: 120, color: '#a66ad8', pips: 4 },
  { name: 'Warlord', min: 200, color: '#d9534f', pips: 5 },
  { name: 'Mythic', min: 320, color: '#e9c46a', pips: 6 },
]

export function tierFor(points: number): Tier {
  let found = TIERS[0] as Tier
  for (const tier of TIERS) {
    if (points >= tier.min) found = tier
  }
  return found
}

export function nextTier(points: number): Tier | null {
  return TIERS.find((tier) => tier.min > points) ?? null
}

export function initials(name: string): string {
  const clean = name.replace(/[^A-Za-z0-9]/g, '')
  return (clean.slice(0, 2) || '??').toUpperCase()
}
