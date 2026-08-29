import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#050505", // True black for trading terminal
        foreground: "#E5E5E5",
        accent: {
          400: "#2dd4bf", // Teal 400 (money recovered)
          500: "#14b8a6", // Teal 500
          600: "#0d9488", // Teal 600
        },
        surface: "#171717", // Slightly lighter for cards/sidebar
        surface2: "#262626", // Borders or active items
        danger: "#ef4444", // Red for exceptions
      },
    },
  },
  plugins: [],
};
export default config;
