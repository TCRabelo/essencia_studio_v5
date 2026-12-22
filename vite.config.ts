import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Both HTML pages must be included in the production build.
// The Studio loads campanhas.html from an iframe and also supports direct access.
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      input: {
        main: 'index.html',
        campanhas: 'campanhas.html',
      },
    },
  },
})
