const COLORS = ["#ff5a66", "#ffd166", "#4ade80", "#60a5fa", "#ffe1f0"];
const SEGMENT = 64;
const SEGMENTS = 42; // wide enough for 2700px screens

/** A string of Christmas lights across the top. Bulbs twinkle out of step with each other. */
export function Lights() {
  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-x-0 top-0 z-30 flex h-[52px] justify-center overflow-hidden"
    >
      <div className="flex shrink-0" style={{ width: SEGMENT * SEGMENTS }}>
        {Array.from({ length: SEGMENTS }, (_, i) => {
          const color = COLORS[i % COLORS.length];
          return (
            <svg key={i} width={SEGMENT} height={52} viewBox={`0 0 ${SEGMENT} 52`} className="shrink-0">
              <path
                d={`M0 5 Q${SEGMENT / 2} 24 ${SEGMENT} 5`}
                fill="none"
                stroke="#050b18"
                strokeWidth="2.2"
                strokeLinecap="round"
              />
              <g className="animate-bulb" style={{ animationDelay: `${(i % 7) * 0.37}s` }}>
                <rect x={SEGMENT / 2 - 3} y="13" width="6" height="6" rx="1.5" fill="#0c1424" />
                <ellipse
                  cx={SEGMENT / 2}
                  cy="25"
                  rx="5.2"
                  ry="7.4"
                  fill={color}
                  style={{ filter: `drop-shadow(0 0 7px ${color})` }}
                />
                <ellipse cx={SEGMENT / 2 - 1.8} cy="22.5" rx="1.3" ry="2.4" fill="white" opacity="0.55" />
              </g>
            </svg>
          );
        })}
      </div>
    </div>
  );
}
