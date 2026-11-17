/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: '#0A0A0A', // Jet black
        'on-primary': '#FFFFFF',
        secondary: '#FF1493', // Punch pink (neon pink)
        'on-secondary': '#FFFFFF',
        accent: '#39FF14', // Neon green
        'on-accent': '#000000',
        background: '#0A0A0A', // Jet black
        foreground: '#FFFFFF',
        card: '#1A1A1A', // Slightly lighter than jet black
        'card-foreground': '#FFFFFF',
        muted: '#2A2A2A',
        'muted-foreground': '#999999',
        border: '#333333',
        destructive: '#FF0000', // Neon red
        'on-destructive': '#FFFFFF',
        ring: '#FF1493', // Punch pink
        'neon-pink': '#FF1493',
        'neon-red': '#FF0000',
        'neon-green': '#39FF14',
        'punch-pink': '#FF1493',
        neon: {
          pink: '#FF1493',
          red: '#FF0000',
          green: '#39FF14',
        },
      },
      fontFamily: {
        heading: ['Space Grotesk', 'system-ui', 'sans-serif'],
        body: ['DM Sans', 'system-ui', 'sans-serif'],
      },
      keyframes: {
        'pulse-ring': {
          '0%': { transform: 'scale(0.95)', opacity: '1' },
          '100%': { transform: 'scale(1.3)', opacity: '0' },
        },
        'dot-pulse': {
          '0%, 100%': { opacity: '0.3' },
          '50%': { opacity: '1' },
        },
        'typing-cursor': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0' },
        },
      },
      animation: {
        'pulse-ring': 'pulse-ring 1.5s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'dot-pulse': 'dot-pulse 1.4s infinite',
        'typing-cursor': 'typing-cursor 1s infinite',
      },
    },
  },
  plugins: [],
  darkMode: 'class',
}
