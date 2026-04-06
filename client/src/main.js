import { createApp } from 'vue'
import App from './App.vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import './styles/variables.css'
import './styles/global.css'
import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'
import DualPaneEditorView from './views/DualPaneEditorView.vue'
import NotesListView from './views/NotesListView.vue'

// 创建路由
const routes = [
  { path: '/', component: HomeView },
  { path: '/editor', component: DualPaneEditorView },
  { path: '/notes', component: NotesListView }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

const app = createApp(App)

app.use(ElementPlus)
app.use(router)
app.mount('#app')