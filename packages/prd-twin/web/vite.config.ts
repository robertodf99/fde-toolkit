import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: '../src/prd_twin/static', emptyOutDir: false,
    rollupOptions: { input: `${mode}.html` },
  },
  esbuild: { jsx: 'automatic', legalComments: 'inline' },
}));
