import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
export default defineConfig({plugins:[react(),tailwindcss()],server:{host:'127.0.0.1',port:5173,strictPort:true,fs:{deny:['.env','.env.*','**/*.pem','**/*.key','**/.git/**','**/.qa/**','**/.runtime/**','**/.venv/**','**/*.db*','**/server/**','**/postiz/**']},proxy:{'/api':{target:'http://127.0.0.1:8000',changeOrigin:true}}}})
