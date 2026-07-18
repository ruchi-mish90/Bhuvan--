/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        void: {
          DEFAULT: '#060912',
          800: '#0A0F1A',
          700: '#0D1420',
          600: '#111A28',
        },
        signal: {
          DEFAULT: '#FF6B35',
          dim: '#B84A22',
          glow: '#FF8F5C',
        },
        telemetry: {
          DEFAULT: '#00D9FF',
          dim: '#0A8FA8',
        },
        sat: {
          green: '#6EE7B7',
          amber: '#FBBF24',
          red: '#FB7185',
        },
        ink: {
          primary: '#E8EDF4',
          muted: '#8B97AC',
          faint: '#5A6478',
        },
        glass: {
          border: 'rgba(255,255,255,0.08)',
          borderStrong: 'rgba(255,255,255,0.16)',
        },
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'sans-serif'],
        body: ['"Inter"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      backgroundImage: {
        'grid-radar': 'linear-gradient(rgba(0,217,255,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(0,217,255,0.06) 1px, transparent 1px)',
        'radial-void': 'radial-gradient(ellipse at top, #0D1420 0%, #060912 70%)',
      },
      backgroundSize: {
        grid: '48px 48px',
      },
      boxShadow: {
        glow: '0 0 24px rgba(255,107,53,0.35)',
        'glow-cyan': '0 0 24px rgba(0,217,255,0.3)',
        panel: '0 8px 32px rgba(0,0,0,0.45)',
      },
      keyframes: {
        scan: {
          '0%': { transform: 'translateY(-100%)' },
          '100%': { transform: 'translateY(100%)' },
        },
        pulseRing: {
          '0%': { transform: 'scale(0.8)', opacity: 0.8 },
          '100%': { transform: 'scale(2.2)', opacity: 0 },
        },
        drift: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-10px)' },
        },
        marquee: {
          '0%': { transform: 'translateX(0)' },
          '100%': { transform: 'translateX(-50%)' },
        },
      },
      animation: {
        scan: 'scan 3s linear infinite',
        pulseRing: 'pulseRing 2s cubic-bezier(0,0,0.2,1) infinite',
        drift: 'drift 6s ease-in-out infinite',
        marquee: 'marquee 30s linear infinite',
      },
    },
  },
  plugins: [],
}
