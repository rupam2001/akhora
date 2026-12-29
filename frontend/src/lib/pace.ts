export const SLOWEST = 0.7;
export const FASTEST = 1.3;

/** The AI's speaking speed, remembered between conversations. 1 is normal. */
export function savedPace() {
  const pace = Number(localStorage.getItem('pace') ?? 1);
  return pace >= SLOWEST && pace <= FASTEST ? pace : 1;
}

export const savePace = (pace: number) => localStorage.setItem('pace', String(pace));
