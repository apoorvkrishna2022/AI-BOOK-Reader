/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      keyframes: {
        slide: {
          '0%': { transform: 'translateX(-150%)' },
          '100%': { transform: 'translateX(500%)' },
        },
        'thinking-dot': {
          '0%, 60%, 100%': { transform: 'translateY(0)', opacity: '0.4' },
          '30%': { transform: 'translateY(-4px)', opacity: '1' },
        },
      },
      animation: {
        slide: 'slide 1.4s ease-in-out infinite',
        'thinking-dot': 'thinking-dot 1.2s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}

