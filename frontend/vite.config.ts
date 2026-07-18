import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { viteStaticCopy } from 'vite-plugin-static-copy'

// Cesium's officially documented Vite setup (see
// https://cesium.com/blog/2024/02/13/configuring-vite-or-webpack-for-cesiumjs/).
// This replaces the earlier attempt using the community `vite-plugin-cesium`
// package, which — combined with Vite's dependency optimizer — was causing
// cascading "does not provide an export named 'default'" errors on Cesium's
// internal CommonJS dependencies (mersenne-twister, urijs, ...). Cesium's own
// docs state that as of v1.114 these packages no longer need special
// treatment when static assets + CESIUM_BASE_URL are wired up this way.
const cesiumSource = 'node_modules/cesium/Build/Cesium'
const cesiumBaseUrl = 'cesiumStatic'

export default defineConfig({
  plugins: [
    react(),
    viteStaticCopy({
      targets: [
        { src: `${cesiumSource}/ThirdParty`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Workers`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Assets`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Widgets`, dest: cesiumBaseUrl },
      ],
    }),
  ],
  define: {
    // Tells CesiumJS at runtime where to find its own static assets
    // (workers, textures, etc.) — copied to /cesiumStatic by the plugin above.
    CESIUM_BASE_URL: JSON.stringify(cesiumBaseUrl),
  },
})
