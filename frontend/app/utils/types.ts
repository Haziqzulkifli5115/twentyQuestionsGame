export interface User {
  email: string
  username: string
  in_game_id: string
  created_at: string
}

export interface Usage {
  input_tokens: number
  output_tokens: number
  cost_usd: number
}

export interface Stats {
  rank: number | null
  points: number
  wins: number
  played: number
  best: number | null
  usage: Usage
}

export interface Profile extends User {
  stats: Stats
}

export interface AuthResult {
  token: string
  user: User
}

export interface HistoryEntry {
  kind: 'ask' | 'guess' | 'hint' | 'reveal'
  text: string
  reply: string
}

export interface GameView {
  id: string
  category: string
  history: HistoryEntry[]
  used: number
  max: number
  left: number
  status: 'playing' | 'won' | 'lost'
  hint_ready: boolean
  hint_used: boolean
  points: number
  usage: Usage
  answer: string | null
}

export interface LeaderboardEntry {
  rank: number
  username: string
  in_game_id: string
  points: number
  wins: number
  played: number
  best: number | null
  is_me: boolean
}

export interface Leaderboard {
  entries: LeaderboardEntry[]
  me: LeaderboardEntry | null
}

export const CATEGORY_ICONS: Record<string, string> = {
  animal: '🐾',
  food: '🍽️',
  object: '📦',
  place: '📍',
}
