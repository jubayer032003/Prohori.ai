import type { Config } from "tailwindcss";

export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        surface: { 950: "#0b0f14", 900: "#11171f", 800: "#18212c", 700: "#273443" },
        signal: { emerald: "#38d996", amber: "#f4b942", red: "#ef6461" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
} satisfies Config;
