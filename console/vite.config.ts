import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import {localizeTemplates} from './localeTemplates'
export default defineConfig({plugins:[localizeTemplates(),vue()], build:{sourcemap:false}})
