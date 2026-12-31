type Point = { period_end: string | null; value: number | null }
export type Overlay = { key?: string; label: string; unit: string; points: Point[]; status?: string }

const palette = ['blue', 'warn', 'gain', 'loss', 'ink', 'teal']

export function overlayLines(overlays: Overlay[], days: string[], start: number, end: number, hidden: string[] = [], offset = 0) {
  const values = new Map<string, number[]>()
  const lines = overlays.map((series, position) => {
    const index = offset + position
    const off = hidden.includes(series.key ?? series.label)
    const points = series.points.filter((p) => p.period_end && p.period_end <= days[end])
    const first = points.findLastIndex((p) => p.period_end! <= days[start])
    const visible = points.slice(Math.max(first, 0)).map((point) => ({
      ...point,
      at: days.findIndex((day, i) => i >= start && day >= point.period_end!),
    }))
    const amounts = visible.flatMap((p) => p.value === null ? [] : [p.value])
    if (!off && amounts.length) values.set(series.unit, [...(values.get(series.unit) ?? []), ...amounts])
    return {
      ...series,
      off,
      index,
      visible,
      color: 'var(--color-' + palette[index % palette.length] + ')',
      dash: ['', '6 3', '2 3'][Math.floor(index / palette.length) % 3],
    }
  })
  const scales = new Map([...values].map(([unit, amounts]) => {
    const high = Math.max(...amounts)
    const low = Math.min(...amounts)
    const pad = (high - low) * 0.1 || Math.abs(high) * 0.1 || 1
    return [unit, { unit, top: high + pad, span: high - low + 2 * pad }]
  }))
  const paths = lines.map((line) => {
    const scale = scales.get(line.unit)
    const x = (at: number) => 1000 * (at - start) / Math.max(1, end - start)
    let path = ''
    let drawing = false
    for (const point of line.visible) {
      const connected = drawing
      if (connected) path += 'H' + x(point.at)
      drawing = point.value !== null
      if (point.value === null || !scale) continue
      const y = 400 * (scale.top - point.value) / scale.span
      path += (connected ? 'V' : 'M' + x(point.at) + ',') + y
      if (point.at === end) path += 'h0'
    }
    if (drawing) path += 'H' + x(end)
    return { ...line, path }
  })
  return { paths, units: scales.size, axis: scales.size === 1 ? [...scales.values()][0] : undefined }
}
