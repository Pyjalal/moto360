import { useEffect, useRef } from 'react'

export type Point = [number, number]
export type SceneTrack = {
  track_id: number
  cls: string
  position_metres: Point
  velocity_metres_s: Point
}

export type SceneFrame = {
  t_s: number
  tracks: SceneTrack[]
  decision: { state: string; reasons: string[] }
  time_to_conflict_s: number | null
}

export type SceneResult = {
  title: string
  synthetic: boolean
  lanes: Point[][]
  junction: { turning_zone: { polygon_metres: Point[] }; conflict_zone: { polygon_metres: Point[] } }
  tracks: { track_id: number; class: string }[]
  frames: SceneFrame[]
  forecast_horizon_s: number
  warning_at_s: number | null
  warning_lead_s: number | null
}

const WIDTH = 840
const HEIGHT = 380
const PAD = 30

export function ScenarioMap({ scene, reference, index }: { scene: SceneResult; reference?: SceneResult; index: number }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const frame = scene.frames[index]
  useEffect(() => {
    const ctx = ref.current?.getContext('2d')
    if (!ctx) return
    const conflict = scene.junction.conflict_zone.polygon_metres
    const turning = scene.junction.turning_zone.polygon_metres
    const points = [...scene.lanes.flat(), ...conflict, ...turning]
    const trails = new Map<number, Point[]>()
    scene.frames.forEach((sample, sampleIndex) => {
      for (const track of sample.tracks) {
        points.push(track.position_metres)
        if (sampleIndex <= index) {
          const trail = trails.get(track.track_id) ?? []
          trail.push(track.position_metres)
          trails.set(track.track_id, trail)
        }
      }
    })
    reference?.frames.forEach((sample) => sample.tracks.forEach((track) => points.push(track.position_metres)))
    let minX = 0, maxX = 1, minY = 0, maxY = 1
    for (const [x, y] of points) {
      minX = Math.min(minX, x)
      maxX = Math.max(maxX, x)
      minY = Math.min(minY, y)
      maxY = Math.max(maxY, y)
    }
    const scale = Math.min((WIDTH - 2 * PAD) / (maxX - minX), (HEIGHT - 2 * PAD) / (maxY - minY))
    const project = ([x, y]: Point): Point => [
      WIDTH / 2 + (x - (minX + maxX) / 2) * scale,
      HEIGHT / 2 - (y - (minY + maxY) / 2) * scale,
    ]
    const path = (coordinates: Point[], line: string, fill?: string) => {
      if (coordinates.length === 0) return
      ctx.beginPath()
      ctx.moveTo(...project(coordinates[0]))
      coordinates.slice(1).forEach((point) => ctx.lineTo(...project(point)))
      if (fill) {
        ctx.closePath()
        ctx.fillStyle = fill
        ctx.fill()
      }
      ctx.strokeStyle = line
      ctx.stroke()
    }
    ctx.fillStyle = '#111720'
    ctx.fillRect(0, 0, WIDTH, HEIGHT)
    ctx.lineWidth = 1.5
    scene.lanes.forEach((lane) => path(lane, '#526174', '#263143'))
    path(turning, '#eead4c', '#473926')
    path(conflict, '#ff7979', '#582e38')
    for (const track of frame.tracks) {
      const colour = track.cls === 'motorcycle' ? '#8cc8ff' : '#f7c47e'
      const [x, y] = track.position_metres
      const [vx, vy] = track.velocity_metres_s
      const [u, v] = project([x, y])
      ctx.lineWidth = 2
      path(trails.get(track.track_id) ?? [], colour)
      ctx.setLineDash([6, 5])
      path([[x, y], [x + vx * scene.forecast_horizon_s, y + vy * scene.forecast_horizon_s]], colour)
      ctx.setLineDash([])
      ctx.beginPath()
      ctx.arc(u, v, 6, 0, 2 * Math.PI)
      ctx.fillStyle = colour
      ctx.fill()
      ctx.font = '14px system-ui'
      ctx.fillText(`#${track.track_id}`, u + 10, v - 8)
    }
  }, [frame, index, scene, reference])

  return (
    <figure className="scene-map">
      <canvas ref={ref} width={WIDTH} height={HEIGHT} role="img"
        aria-label={`Top-down junction at ${frame.t_s.toFixed(2)} seconds with ${frame.tracks.length} visible tracks`} />
      <figcaption>Amber zone: turn approach. Red zone: conflict area. Solid lines: history. Dashes: projected motion.</figcaption>
    </figure>
  )
}
