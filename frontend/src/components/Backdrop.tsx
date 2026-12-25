/**
 * The winter night behind everything: sky gradient, twinkling stars, a moon, drifting aurora,
 * and snowy hills with pine trees. Pure markup + CSS, so it costs almost nothing to render.
 * Positions come from a seeded random generator so server and browser draw the same scene.
 */

function mulberry32(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const rand = mulberry32(2412);
const STAR_COLORS = ["#ffffff", "#dcecff", "#fff1c9", "#cfe0ff"];

const STARS = Array.from({ length: 120 }, () => ({
  left: (rand() * 100).toFixed(2),
  top: (rand() * 72).toFixed(2),
  size: (0.8 + rand() * 1.8).toFixed(2),
  delay: (rand() * 6).toFixed(2),
  duration: (2.4 + rand() * 3.6).toFixed(2),
  color: STAR_COLORS[Math.floor(rand() * STAR_COLORS.length)],
}));

interface PineSpec {
  x: number;
  base: number;
  height: number;
  shade: number;
}

const PINES: PineSpec[] = Array.from({ length: 30 }, (_, i) => ({
  x: Math.round((i / 29) * 1640 - 20 + (rand() - 0.5) * 36),
  base: Math.round(196 + rand() * 18),
  height: Math.round(60 + rand() * 96),
  shade: Math.floor(rand() * 3),
}));
const PINE_COLORS = ["#0b2a3f", "#0e3447", "#0a2338"];

function Pine({ x, base, height, shade }: PineSpec) {
  const w = height * 0.46;
  const tiers = 4;
  const color = PINE_COLORS[shade];
  const parts: React.ReactNode[] = [];
  for (let i = 0; i < tiers; i++) {
    const top = base - height + (i * height * 0.62) / tiers;
    const bottom = base - height * 0.16 - ((tiers - 1 - i) * height * 0.12) / 1.2;
    const half = (w / 2) * (0.5 + (i + 1) / (tiers * 1.3));
    parts.push(
      <polygon key={`t${i}`} points={`${x},${top} ${x - half},${bottom} ${x + half},${bottom}`} fill={color} />,
      <polygon
        key={`s${i}`}
        points={`${x},${top} ${x - half * 0.55},${top + (bottom - top) * 0.42} ${x + half * 0.55},${top + (bottom - top) * 0.42}`}
        fill="#dcecff"
        opacity="0.55"
      />,
    );
  }
  return (
    <g>
      <rect x={x - 2.5} y={base - height * 0.18} width="5" height={height * 0.2} fill="#1b1410" />
      {parts}
    </g>
  );
}

export function Backdrop({ dim = false }: { dim?: boolean }) {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 overflow-hidden">
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(120% 80% at 80% 0%, #17306a 0%, rgba(23,48,106,0) 55%), linear-gradient(180deg, #050b1c 0%, #09153a 45%, #0f2150 78%, #17306a 100%)",
        }}
      />

      {/* aurora */}
      <div className="absolute inset-0 mix-blend-screen">
        <div
          className="absolute -left-[10%] top-[6%] h-[38vh] w-[70vw] animate-aurora rounded-full opacity-60 blur-3xl"
          style={{ background: "linear-gradient(90deg, rgba(70,197,138,0) 0%, rgba(70,197,138,0.55) 40%, rgba(56,189,248,0.35) 70%, rgba(56,189,248,0) 100%)" }}
        />
        <div
          className="absolute right-[-12%] top-[14%] h-[30vh] w-[60vw] animate-aurora rounded-full opacity-50 blur-3xl"
          style={{
            animationDelay: "-7s",
            background: "linear-gradient(90deg, rgba(139,92,246,0) 0%, rgba(139,92,246,0.45) 45%, rgba(236,72,153,0.28) 75%, rgba(236,72,153,0) 100%)",
          }}
        />
        <div
          className="absolute left-[18%] top-[2%] h-[22vh] w-[50vw] animate-aurora rounded-full opacity-40 blur-3xl"
          style={{
            animationDelay: "-12s",
            background: "linear-gradient(90deg, rgba(125,224,174,0) 0%, rgba(125,224,174,0.45) 50%, rgba(125,224,174,0) 100%)",
          }}
        />
      </div>

      {/* stars */}
      {STARS.map((s, i) => (
        <span
          key={i}
          className="absolute animate-twinkle rounded-full"
          style={{
            left: `${s.left}%`,
            top: `${s.top}%`,
            width: `${s.size}px`,
            height: `${s.size}px`,
            background: s.color,
            boxShadow: `0 0 ${Number(s.size) * 3}px ${s.color}`,
            animationDelay: `${s.delay}s`,
            animationDuration: `${s.duration}s`,
          }}
        />
      ))}

      {/* moon */}
      <div
        className="absolute right-[7%] top-[11%] h-20 w-20 rounded-full transition-opacity duration-1000 sm:h-28 sm:w-28"
        style={{
          opacity: dim ? 0.22 : 1,
          background:
            "radial-gradient(circle at 35% 32%, #fffdf2 0%, #fff0c4 45%, #f2d994 100%)",
          boxShadow: "0 0 70px 18px rgba(255,236,176,0.22), 0 0 160px 60px rgba(255,236,176,0.08)",
        }}
      >
        <span className="absolute left-[22%] top-[30%] h-[16%] w-[16%] rounded-full bg-[#e8cf8c]/60" />
        <span className="absolute left-[56%] top-[50%] h-[22%] w-[22%] rounded-full bg-[#e8cf8c]/50" />
        <span className="absolute left-[40%] top-[68%] h-[10%] w-[10%] rounded-full bg-[#e8cf8c]/50" />
      </div>

      {/* hills and pines */}
      <svg
        className="absolute inset-x-0 bottom-0 h-[26vh] min-h-[150px] w-full"
        viewBox="0 0 1600 240"
        preserveAspectRatio="xMidYMax slice"
      >
        <defs>
          <linearGradient id="hill-back" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#6f95cc" />
            <stop offset="1" stopColor="#1b3a72" />
          </linearGradient>
          <linearGradient id="hill-front" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#e4efff" />
            <stop offset="0.5" stopColor="#a9c6ec" />
            <stop offset="1" stopColor="#3e68a8" />
          </linearGradient>
        </defs>
        <path
          d="M0 150 Q220 90 430 140 T860 120 T1260 150 T1600 110 V240 H0 Z"
          fill="url(#hill-back)"
          opacity="0.75"
        />
        <g opacity="0.95">
          {PINES.map((p, i) => (
            <Pine key={i} {...p} />
          ))}
        </g>
        <path
          d="M0 205 Q260 170 520 200 T1040 190 T1600 196 V240 H0 Z"
          fill="url(#hill-front)"
          opacity="0.85"
        />
      </svg>
    </div>
  );
}
