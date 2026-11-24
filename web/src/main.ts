import { createApp } from 'vue'
import 'leaflet/dist/leaflet.css'
import './style.css'
import './assets/animations.css'
import App from './App.vue'

// Đảm bảo cố định chế độ sáng, loại bỏ thuộc tính theme tối cũ
document.documentElement.removeAttribute('data-theme');

createApp(App).mount('#app')

