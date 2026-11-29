/**
 * The trailer's cinematic stage: a separate page (trailer/stage/) that renders the real game's
 * Playroom, Hub and Pipwick with a scripted camera, for frame-by-frame capture
 * (trailer/scripts/capture-stage.cjs). It is not part of the game's build and adds no dependencies.
 *
 *   npx vite build --config trailer/vite.config.ts      → trailer/stage-dist/
 *   npx vite preview --config trailer/vite.config.ts --port 4400 --strictPort
 */
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { resolve } from 'node:path';
import { voiceFiles } from '../vite.config';

export default defineConfig({
  root: resolve(__dirname, 'stage'),
  base: './',
  publicDir: resolve(__dirname, '../public'),
  plugins: [react(), voiceFiles()],
  build: { outDir: resolve(__dirname, 'stage-dist'), emptyOutDir: true, chunkSizeWarningLimit: 6000 },
  preview: { port: 4400, strictPort: true },
});
