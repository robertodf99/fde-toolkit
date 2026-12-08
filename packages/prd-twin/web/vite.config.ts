import { defineConfig } from 'vite';
import { readFileSync } from 'node:fs';
import { viteSingleFile } from 'vite-plugin-singlefile';

export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: '../src/prd_twin/static', emptyOutDir: false, modulePreload: false,
    rollupOptions: { input: `${mode}.html`, output: { banner: ['react','react-dom','scheduler','d3-force','d3-dispatch','d3-quadtree','d3-timer'].map(name => '/*! '+name+'\n'+readFileSync('node_modules/'+name+'/LICENSE','utf8')+'*/').join('\n') } },
  },
  esbuild: { jsx: 'automatic', legalComments: 'inline' },
}));
