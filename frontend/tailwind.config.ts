import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        night: {
          950: "#040916",
          900: "#070f24",
          800: "#0b1733",
          700: "#112347",
          600: "#1a3363",
        },
        frost: {
          50: "#f4f9ff",
          100: "#e3f0ff",
          200: "#c4def8",
          300: "#9ac3ec",
          400: "#6ea4d8",
        },
        gold: {
          200: "#fde9b0",
          300: "#f9d778",
          400: "#f5c24a",
          500: "#e8a82a",
        },
        berry: {
          400: "#ff6b76",
          500: "#ee4455",
          600: "#c92a3c",
          700: "#9d1c2c",
        },
        holly: {
          300: "#7fe0ae",
          400: "#46c58a",
          500: "#25a56b",
          600: "#17794d",
        },
      },
      fontFamily: {
        display: ['"Fraunces Variable"', "Georgia", "serif"],
        sans: ['"Manrope Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
      },
      keyframes: {
        twinkle: {
          "0%, 100%": { opacity: "0.25" },
          "50%": { opacity: "1" },
        },
        bulb: {
          "0%, 100%": { opacity: "0.45", filter: "brightness(0.8)" },
          "50%": { opacity: "1", filter: "brightness(1.35)" },
        },
        aurora: {
          "0%, 100%": { transform: "translate3d(-6%, 0, 0) scale(1)" },
          "50%": { transform: "translate3d(8%, -4%, 0) scale(1.18)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "0% 50%" },
          "100%": { backgroundPosition: "200% 50%" },
        },
        float: {
          "0%, 100%": { transform: "translateY(0) rotate(-1deg)" },
          "50%": { transform: "translateY(-6px) rotate(1.5deg)" },
        },
        rise: {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        caret: {
          "0%, 49%": { opacity: "1" },
          "50%, 100%": { opacity: "0" },
        },
        pulsering: {
          "0%": { boxShadow: "0 0 0 0 rgba(255,107,118,0.55)" },
          "100%": { boxShadow: "0 0 0 16px rgba(255,107,118,0)" },
        },
        sparkle: {
          "0%, 100%": { transform: "scale(0.6) rotate(0deg)", opacity: "0" },
          "50%": { transform: "scale(1.1) rotate(45deg)", opacity: "1" },
        },
      },
      animation: {
        twinkle: "twinkle 3.4s ease-in-out infinite",
        bulb: "bulb 2.6s ease-in-out infinite",
        aurora: "aurora 18s ease-in-out infinite",
        shimmer: "shimmer 6s linear infinite",
        float: "float 6s ease-in-out infinite",
        rise: "rise 0.5s ease-out both",
        caret: "caret 1s steps(1) infinite",
        pulsering: "pulsering 1.4s ease-out infinite",
        sparkle: "sparkle 2.4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
