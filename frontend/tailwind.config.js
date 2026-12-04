/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#07070B',
        surface: '#0E0E14',
        raised: '#15151D',
        line: '#22222C',
        'line-strong': '#2F2F3B',
        fg: '#ECECF1',
        muted: '#8B8B9A',
        faint: '#5C5C6B',
        brand: { DEFAULT: '#8B5CF6', soft: '#A78BFA', deep: '#5B30C9' },
        allow: '#3DD68C',
        ask: '#F5B83D',
        block: '#F2555A',
        crown: '#E3B341',
      },
      fontFamily: {
        sans: ['"Geist Variable"', 'system-ui', 'sans-serif'],
        mono: ['"Geist Mono Variable"', 'ui-monospace', 'monospace'],
      },
      letterSpacing: { tightest: '-0.045em' },
      keyframes: {
        marquee: { '0%': { transform: 'translateX(0)' }, '100%': { transform: 'translateX(-50%)' } },
        blink: { '0%,50%': { opacity: 1 }, '51%,100%': { opacity: 0 } },
        scan: { '0%': { transform: 'translateY(-10%)' }, '100%': { transform: 'translateY(110%)' } },
        pulseDot: { '0%,100%': { opacity: 1 }, '50%': { opacity: 0.35 } },
      },
      animation: {
        marquee: 'marquee 60s linear infinite',
        blink: 'blink 1s step-end infinite',
        scan: 'scan 1.1s ease-in-out',
        pulseDot: 'pulseDot 1.6s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
