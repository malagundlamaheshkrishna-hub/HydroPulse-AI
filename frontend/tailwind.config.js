/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        brand: {
          green: '#4CAF4F',
          'green-dark': '#388E3C',
          'green-light': '#E8F5E9',
          'green-tint': '#F0FDF4',
          accent: '#2E7D32'
        },
        surface: {
          bg: '#F5F7FA',
          card: '#FFFFFF',
          cardMuted: '#F8FAFC',
          border: '#E2E8F0',
          borderDark: '#CBD5E1',
          textDark: '#263238',
          textMuted: '#717171',
          footer: '#263238'
        }
      }
    },
  },
  plugins: [],
}
