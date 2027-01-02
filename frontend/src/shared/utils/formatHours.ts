/** Minutes as hours and minutes, such as "37:30 h". */
export function formatHours(minutes: number): string {
  const whole = Math.round(minutes)
  const hours = Math.floor(whole / 60)
  const rest = whole % 60
  return `${hours}:${String(rest).padStart(2, '0')} h`
}
