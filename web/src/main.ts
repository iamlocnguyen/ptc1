import { createApp } from 'vue'
import 'leaflet/dist/leaflet.css'
import './style.css'
import './assets/animations.css'
import App from './App.vue'

// Enforce light mode per Table 3.67 UI specification
document.documentElement.removeAttribute('data-theme');

createApp(App).mount('#app')

