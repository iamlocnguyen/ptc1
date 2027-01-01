import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'leaflet/dist/leaflet.css'
import './style.css'
import './assets/animations.css'
import App from './App.vue'

// Enforce light mode per Table 3.67 UI specification
document.documentElement.removeAttribute('data-theme');

const app = createApp(App)
app.use(createPinia())
app.mount('#app')

