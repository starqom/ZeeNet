import path from 'path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'
import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'

// https://vite.dev/config/
export default defineConfig({
  server: {
    host: '127.0.0.1',
    port: 8585,
    strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:8282' },
    fs: { strict: true, allow: [__dirname] },
  },
  plugins: [
    tanstackRouter({
      target: 'react',
      routeFileIgnorePattern:
        '^(?!__root[.]tsx$|_authenticated$|index[.]tsx$|route[.]tsx$|users[.]tsx$|settings$|profile[.]tsx$|account[.]tsx$|notifications[.]tsx$|settings[.]otp[.]tsx$|[(]auth[)]$|sign-in[.]tsx$|sign-up[.]tsx$|forgot-password[.]tsx$|identity[.]tsx$|contacts[.]tsx$|recipients[.]tsx$|admin$).+',
      autoCodeSplitting: true,
    }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
})
