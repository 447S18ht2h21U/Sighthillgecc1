export default {
  esbuild: {
    jsx: 'automatic'
  },
  build: {
    target: 'es2018',
    outDir: 'dist',
    emptyOutDir: true
  }
};
