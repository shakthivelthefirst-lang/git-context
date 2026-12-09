/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0D1117',
        surface: '#161B22',
        elevated: '#1C2128',
        borderSubtle: '#30363D',
        textPrimary: '#E6EDF3',
        textMuted: '#8B949E',
        accentBlue: '#3B82F6',
        accentGreen: '#22C55E',
        accentPurple: '#A855F7',
        accentAmber: '#F59E0B',
        accentRed: '#EF4444',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
