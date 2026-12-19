export function smooth(pts) {
  let d = `M${pts[0][0]},${pts[0][1]}`
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6]
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6]
    d += ` C${c1[0]},${c1[1]} ${c2[0]},${c2[1]} ${p2[0]},${p2[1]}`
  }
  return d
}

export function Spark({ color, values }) {
  const W = 100, H = 40, max = Math.max(...values) || 1
  const pts = values.map((y, i) => [(i * W) / (values.length - 1), H - 4 - (y / max) * (H - 10)])
  const d = smooth(pts)
  const id = 'g' + color.slice(1)
  return (
    <svg className="spark" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity=".25" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${d} L${W},${H} L0,${H} Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={color} strokeWidth="1.8" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

export function TrendChart({ series, labels }) {
  const L = 34, R = 430, T = 10, B = 165
  const X = (i) => L + 30 + i * ((R - L - 60) / 3)
  const Y = (v) => B - (v / 100) * (B - T)
  return (
    <svg id="trend" viewBox="0 0 440 190" preserveAspectRatio="none">
      {[0, 25, 50, 75, 100].map((g) => (
        <g key={g}>
          <line x1={L} x2={R} y1={Y(g)} y2={Y(g)} stroke="#e4e9e7" />
          <text x={L - 8} y={Y(g) + 4} fontSize="10" textAnchor="end" fill="#14231e">{g}</text>
        </g>
      ))}
      {labels.map((w, i) => (
        <text key={w} x={X(i)} y="184" fontSize="10" textAnchor="middle" fill="#14231e">{w}</text>
      ))}
      {series.map((s, k) => {
        const pts = s.v.map((v, i) => [X(i), Y(v)])
        const d = smooth(pts)
        return (
          <g key={k}>
            <linearGradient id={`t${k}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={s.c} stopOpacity=".18" />
              <stop offset="1" stopColor={s.c} stopOpacity="0" />
            </linearGradient>
            <path d={`${d} L${X(3)},${B} L${X(0)},${B} Z`} fill={`url(#t${k})`} />
            <path d={d} fill="none" stroke={s.c} strokeWidth="2" />
            {pts.map((p, i) => (
              <circle key={i} cx={p[0]} cy={p[1]} r="3.5" fill={s.c} stroke="#fff" strokeWidth="1.5" />
            ))}
          </g>
        )
      })}
    </svg>
  )
}
