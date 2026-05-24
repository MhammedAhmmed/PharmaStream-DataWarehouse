// import { defineConfig } from 'vite';
// import react from '@vitejs/plugin-react';

// // https://vitejs.dev/config/
// export default defineConfig({
//   plugins: [react()],
//   optimizeDeps: {
//     exclude: ['lucide-react'],
//   },
//   server: {
//     proxy: {
//       '/api': {
//         target: import.meta.env.VITE_API_URL || 'http://localhost:8001',
//         // target: 'http://127.0.0.1:8000',
//         changeOrigin: true,
//         rewrite: (path) => path.replace(/^\/api/, '/playground'),
//       },
//     },
//   },
// });
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  // Load environment variables based on the current mode (development/production)
  const env = loadEnv(mode, process.cwd(), '');

  return {
    plugins: [react()],
    optimizeDeps: {
      exclude: ['lucide-react'],
    },
    server: {
      host: true, // Keep this true for Docker!
      watch: { usePolling: true }, // Keep this for Docker hot-reloading!
      proxy: {
        '/api': {
          // Use the loaded environment variable, fallback to localhost
          target: env.VITE_API_URL || 'http://localhost:8001',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, '/playground'),
        },
      },
    },
  };
});