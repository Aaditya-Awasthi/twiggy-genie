/** A tiny snow globe with a pine inside: the Genie's "lamp". */
export function SnowGlobe({ size = 44, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      className={className}
      role="img"
      aria-label="Genie snow globe"
    >
      <defs>
        <radialGradient id="glass" cx="35%" cy="28%" r="80%">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.55" />
          <stop offset="0.45" stopColor="#9ad4ff" stopOpacity="0.22" />
          <stop offset="1" stopColor="#2b5da8" stopOpacity="0.55" />
        </radialGradient>
        <linearGradient id="base" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="#f9d778" />
          <stop offset="1" stopColor="#b9801c" />
        </linearGradient>
        <clipPath id="ball">
          <circle cx="32" cy="29" r="22" />
        </clipPath>
      </defs>
      <circle cx="32" cy="29" r="22" fill="#0e2a5c" />
      <g clipPath="url(#ball)">
        <ellipse cx="32" cy="50" rx="26" ry="9" fill="#eaf4ff" />
        <polygon points="32,12 24,26 40,26" fill="#1f8a5b" />
        <polygon points="32,19 21,36 43,36" fill="#25a56b" />
        <polygon points="32,27 18,46 46,46" fill="#2fbf7e" />
        <rect x="30" y="44" width="4" height="5" fill="#6b4423" />
        <circle cx="32" cy="12" r="2.4" fill="#f9d778" />
        <circle cx="26" cy="33" r="1.6" fill="#ff5a66" />
        <circle cx="38" cy="40" r="1.6" fill="#ffd166" />
        <circle cx="20" cy="22" r="1" fill="white" />
        <circle cx="44" cy="20" r="1.2" fill="white" />
        <circle cx="14" cy="34" r="0.9" fill="white" />
        <circle cx="49" cy="33" r="0.9" fill="white" />
      </g>
      <circle cx="32" cy="29" r="22" fill="url(#glass)" stroke="#cfe6ff" strokeOpacity="0.7" strokeWidth="1.2" />
      <path d="M45 15 Q50 20 51 27" stroke="white" strokeOpacity="0.7" strokeWidth="2" fill="none" strokeLinecap="round" />
      <path d="M14 56 Q32 50 50 56 L53 62 H11 Z" fill="url(#base)" />
      <rect x="11" y="60" width="42" height="3" rx="1.5" fill="#8a5a12" />
    </svg>
  );
}
