/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/**/*.test.{ts,tsx}',
        'src/main.tsx',
        'src/test/**',
        'src/api/types.ts', // type-only declarations
        'src/components/RouteMap.tsx', // Leaflet can't render in jsdom; browser-verified
      ],
      // Regression guards, set below current levels for headroom. Chart
      // components are largely declarative Recharts JSX that jsdom can't render,
      // which caps function/branch coverage.
      thresholds: {
        statements: 85,
        lines: 85,
        functions: 70,
        branches: 72,
      },
    },
  },
});
