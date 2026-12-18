import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        agri: {
          forest: "var(--color-forest-900)",
          "forest-light": "var(--color-forest-800)",
          secondary: "var(--color-secondary-green)",
          olive: "var(--color-olive-green)",
          lime: "var(--color-accent-lime)",
          ivory: "var(--color-warm-ivory)",
          "ivory-muted": "var(--color-ivory-muted)",
          ink: "var(--color-ink-primary)",
          muted: "var(--color-ink-secondary)",
          border: "var(--color-border)",
          "border-strong": "var(--color-border-strong)",
        },
        // Preserve legacy primary/secondary scales for existing JSX pages
        primary: {
          50: "#f0fdf4",
          100: "#dcfce7",
          200: "#bbf7d0",
          300: "#86efac",
          400: "#4ade80",
          500: "#22c55e",
          600: "#16a34a",
          700: "#15803d",
          800: "#166534",
          900: "#14532d",
        },
        secondary: {
          50: "#fefce8",
          100: "#fef9c3",
          200: "#fef08a",
          300: "#fde047",
          400: "#facc15",
          500: "#eab308",
          600: "#ca8a04",
          700: "#a16207",
          800: "#854d0e",
          900: "#713f12",
        },
      },
      fontFamily: {
        display: ["Manrope", "Inter", "system-ui", "-apple-system", "sans-serif"],
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      maxWidth: {
        container: "1280px",
      },
      boxShadow: {
        subtle: "var(--shadow-subtle)",
        card: "var(--shadow-card)",
        elevated: "var(--shadow-elevated)",
      },
      borderRadius: {
        sm: "var(--radius-sm)",
        md: "var(--radius-md)",
        lg: "var(--radius-lg)",
        xl: "var(--radius-xl)",
      },
    },
  },
  plugins: [],
};

export default config;
