/**
 * Shared lane palette used by the counting card and the history chart so a
 * lane keeps the same colour in both places.
 */

export const LANE_COLORS = [
  '#48897b',
  '#6ea8fe',
  '#e4b56f',
  '#b58ac2',
  '#7ed6c4',
  '#d37575',
  '#8fa6b6',
]

export function laneColor(laneOrIndex) {
  const index = typeof laneOrIndex === 'number' ? laneOrIndex : Number(laneOrIndex) - 1
  if (!Number.isFinite(index) || index < 0) {
    return LANE_COLORS[0]
  }
  return LANE_COLORS[index % LANE_COLORS.length]
}
