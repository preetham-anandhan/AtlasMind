/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"DM Sans"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        canvas: "#F6F8F7",
        forest: {
          DEFAULT: "#00684A",
          hover: "#00523A",
        },
        spring: "#00ED64",
        mintbg: "#E3FCF7",
      },
    },
  },
  plugins: [],
};
