/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: { 50: '#fff1f4', 100: '#ffe0e8', 200: '#ffc2d1', 300: '#ff94ad', 400: '#ff6a8c', 500: '#ff3f6c', 600: '#e5245a', 700: '#c01749', 800: '#9d1740', 900: '#821839' },
        ink: { 900: '#282c3f', 600: '#535766', 400: '#94969f' },
      },
      fontFamily: { sans: ['Inter', 'Segoe UI', 'system-ui', 'sans-serif'] },
      keyframes: {
        ring: { '0%': { transform: 'scale(1)', opacity: '.55' }, '100%': { transform: 'scale(1.9)', opacity: '0' } },
        bounceDot: { '0%,80%,100%': { transform: 'translateY(0)', opacity: '.4' }, '40%': { transform: 'translateY(-4px)', opacity: '1' } },
        bar: { '0%,100%': { height: '6px' }, '50%': { height: '22px' } },
        rise: { from: { opacity: '0', transform: 'translateY(6px)' }, to: { opacity: '1', transform: 'none' } },
      },
      animation: { ring: 'ring 1.6s ease-out infinite', dot: 'bounceDot 1.2s infinite', bar: 'bar 0.9s ease-in-out infinite', rise: 'rise .25s ease-out' },
    },
  },
  plugins: [],
};
