/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        charcoal: "#241C1A",
        cream: "#FBF3E7",
        creamDeep: "#F3E4CE",
        vermillion: "#E1481C",
        turmeric: "#E8A93D",
        curryLeaf: "#3E6650",
        inkSoft: "#6B5A4F",
      },
      fontFamily: {
        display: ["'Baloo 2'", "sans-serif"],
        body: ["'Inter'", "sans-serif"],
      },
      borderRadius: {
        pill: "999px",
      },
    },
  },
  plugins: [],
}
