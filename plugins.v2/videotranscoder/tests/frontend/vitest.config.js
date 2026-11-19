import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

// 前端组件测试（jsdom + Vuetify），与联邦构建配置相互独立。
// 从插件根目录执行：npm test
export default defineConfig({
  root: fileURLToPath(new URL('../..', import.meta.url)),
  plugins: [vue()],
  test: {
    environment: 'jsdom',
    include: ['tests/frontend/**/*.spec.js'],
    setupFiles: ['tests/frontend/setup.js'],
    globals: true,
    server: {
      deps: {
        inline: ['vuetify'],
      },
    },
  },
})
