/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#070C17',
          900: '#0F172A',
          800: '#1E293B',
          700: '#334155',
        },
        brand: {
          teal: '#0F766E',
          emerald: '#10B981',
          amber: '#D97706',
          orange: '#C2410C',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
