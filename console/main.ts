import {createApp} from 'vue'
import App from './Root.vue'
import './style.css'
import {ui} from './locale'
const app=createApp(App)
app.config.globalProperties.$ui=ui
app.mount('#app')
