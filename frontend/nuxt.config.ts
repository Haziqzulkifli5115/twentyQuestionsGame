export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  ssr: false,
  devtools: { enabled: false },
  devServer: { host: 'localhost', port: 3010 },
  css: [
    '@fontsource/cinzel/600.css',
    '@fontsource/cinzel/700.css',
    '@fontsource/cinzel/900.css',
    '@fontsource/rajdhani/500.css',
    '@fontsource/rajdhani/600.css',
    '@fontsource/rajdhani/700.css',
    '~/assets/css/main.css',
  ],
  runtimeConfig: {
    backendUrl: 'http://127.0.0.1:8401',
  },
  app: {
    head: {
      title: 'Twenty Questions',
      htmlAttrs: { lang: 'en' },
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'Face the Oracle. Twenty questions to uncover the secret.' },
      ],
    },
  },
})
