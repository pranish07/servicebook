import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          50: "#f6f7f9",
          100: "#eceef2",
          200: "#d5dae3",
          300: "#b0bac9",
          400: "#8494aa",
          500: "#64758d",
          600: "#4f5d73",
          700: "#414c5e",
          800: "#394150",
          900: "#333a46",
          950: "#22262f",
        },
        brand: {
          50: "#eefbf7",
          100: "#d5f5eb",
          200: "#aeead9",
          300: "#79d8c2",
          400: "#43bfa6",
          500: "#20a48c",
          600: "#148472",
          700: "#136a5e",
          800: "#14544c",
          900: "#144640",
          950: "#052a27",
        },
        sand: {
          50: "#fbf8f1",
          100: "#f5eedf",
          200: "#eadbbd",
          300: "#ddc293",
          400: "#cfa465",
          500: "#c58c46",
          600: "#b7733a",
          700: "#985a32",
          800: "#7c492f",
          900: "#653d29",
          950: "#371f14",
        },
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        display: ["Georgia", "Cambria", "Times New Roman", "serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(34, 38, 47, 0.06), 0 12px 32px -12px rgba(34, 38, 47, 0.16)",
        lift: "0 2px 4px rgba(34, 38, 47, 0.06), 0 24px 48px -24px rgba(34, 38, 47, 0.28)",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "100%": { transform: "translateX(100%)" },
        },
      },
      animation: {
        "fade-in": "fade-in 180ms ease-out",
        shimmer: "shimmer 1.6s infinite",
      },
    },
  },
  plugins: [],
};

export default config;
