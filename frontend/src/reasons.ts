/** The engine reports speeds in metres per second; the screens show km/h. */
export const readableReason = (reason: string) =>
  reason.replace(/(\d+(?:\.\d+)?) m\/s/g, (_, v: string) => `${(Number(v) * 3.6).toFixed(0)} km/h`)
