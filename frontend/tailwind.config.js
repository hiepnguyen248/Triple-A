/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50:  '#f5f3ff',
          100: '#ede9fe',
          200: '#ddd6fe',
          300: '#c4b5fd',
          400: '#a78bfa',
          500: '#8b5cf6',
          600: '#7c3aed',
          700: '#6d28d9',
          800: '#5b21b6',
          900: '#4c1d95',
        },
        dark: {
          900: '#050810',
          850: '#080d18',
          800: '#0d1117',
          750: '#111827',
          700: '#161d2e',
          650: '#1a2236',
          600: '#1e2a3b',
          550: '#243044',
          500: '#2a374d',
        },
        accent: {
          purple:  '#a855f7',
          indigo:  '#6366f1',
          violet:  '#8b5cf6',
          amber:   '#f59e0b',
          emerald: '#10b981',
          blue:    '#3b82f6',
          cyan:    '#06b6d4',
          red:     '#ef4444',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      animation: {
        'fade-in':      'fadeIn 0.4s ease-out',
        'fade-in-up':   'fadeInUp 0.5s ease-out',
        'slide-in-left':'slideInLeft 0.4s ease-out',
        'slide-in-right':'slideInRight 0.4s ease-out',
        'pulse-glow':   'pulseGlow 2s ease-in-out infinite',
        'shimmer':      'shimmer 1.8s linear infinite',
        'typing':       'typing 1s steps(3) infinite',
        'bounce-soft':  'bounceSoft 1.2s ease-in-out infinite',
        'spin-slow':    'spin 3s linear infinite',
        'scale-in':     'scaleIn 0.3s ease-out',
      },
      keyframes: {
        fadeIn: {
          '0%':   { opacity: '0' },
          '100%': { opacity: '1' },
        },
        fadeInUp: {
          '0%':   { opacity: '0', transform: 'translateY(16px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideInLeft: {
          '0%':   { opacity: '0', transform: 'translateX(-24px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        slideInRight: {
          '0%':   { opacity: '0', transform: 'translateX(24px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 8px 2px rgba(139,92,246,0.3)' },
          '50%':      { boxShadow: '0 0 20px 6px rgba(139,92,246,0.6)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-400px 0' },
          '100%': { backgroundPosition: '400px 0' },
        },
        bounceSoft: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%':      { transform: 'translateY(-6px)' },
        },
        scaleIn: {
          '0%':   { opacity: '0', transform: 'scale(0.9)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
      },
      backgroundImage: {
        'gradient-radial':   'radial-gradient(var(--tw-gradient-stops))',
        'gradient-conic':    'conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))',
        'brand-gradient':    'linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #a855f7 100%)',
        'dark-gradient':     'linear-gradient(180deg, #050810 0%, #0d1117 100%)',
      },
      boxShadow: {
        'glow-purple':  '0 0 20px rgba(139,92,246,0.4)',
        'glow-indigo':  '0 0 20px rgba(99,102,241,0.4)',
        'glow-amber':   '0 0 20px rgba(245,158,11,0.4)',
        'glow-emerald': '0 0 20px rgba(16,185,129,0.4)',
        'glow-blue':    '0 0 20px rgba(59,130,246,0.4)',
        'glow-cyan':    '0 0 20px rgba(6,182,212,0.4)',
        'glow-red':     '0 0 20px rgba(239,68,68,0.4)',
        'card':         '0 4px 24px rgba(0,0,0,0.4)',
        'card-hover':   '0 8px 40px rgba(0,0,0,0.6)',
      },
      backdropBlur: {
        xs: '2px',
      },
    },
  },
  plugins: [],
}
