import {createApp} from 'vue'
import App from './Root.vue'
import './fonts.css'
import './style.css'
import {ui} from './locale'
import Rich from './Rich.vue'
const app=createApp(App)
app.config.globalProperties.$ui=ui
app.component('Rich',Rich)
app.mount('#app')
