import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '../../web/node_modules/@vitejs/plugin-react-swc/index.js'
import tailwindcss from '../../web/node_modules/@tailwindcss/vite/dist/index.mjs'

const here = path.dirname(fileURLToPath(import.meta.url))
const webRoot = path.resolve(here, '../../web')
const webNodeModules = path.join(webRoot, 'node_modules')

export default {
  root: here,
  base: './',
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      { find: '@', replacement: path.resolve(webRoot, 'src') },
      {
        find: /^react$/,
        replacement: path.resolve(webNodeModules, 'react'),
      },
      {
        find: /^react\/jsx-runtime$/,
        replacement: path.resolve(webNodeModules, 'react/jsx-runtime.js'),
      },
      {
        find: /^react\/jsx-dev-runtime$/,
        replacement: path.resolve(
          webNodeModules,
          'react/jsx-dev-runtime.js'
        ),
      },
      {
        find: /^react-dom$/,
        replacement: path.resolve(webNodeModules, 'react-dom'),
      },
      {
        find: /^react-dom\/client$/,
        replacement: path.resolve(webNodeModules, 'react-dom/client.js'),
      },
      {
        find: /^@tanstack\/react-query$/,
        replacement: path.resolve(webNodeModules, '@tanstack/react-query'),
      },
      {
        find: /^@tanstack\/react-router$/,
        replacement: path.resolve(webNodeModules, '@tanstack/react-router'),
      },
    ],
  },
  build: {
    outDir: path.resolve(here, '../../.zeenet/local/ui-harness-dist'),
    emptyOutDir: true,
  },
}
