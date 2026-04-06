import axios from 'axios'

// 创建axios实例
const request = axios.create({
  baseURL: 'http://127.0.0.1:8002', // 指向正确的后端端口8002
  timeout: 300000, // 300秒超时，适应大文件处理
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
request.interceptors.request.use(
  config => {
    // 可以在这里添加请求前的处理逻辑
    return config
  },
  error => {
    console.error('Request Interceptor Error:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  response => {
    const res = response.data
    if (res.code === 0) {
      return res.data
    } else {
      console.error('API Error:', res.message)
      return Promise.reject(new Error(res.message || '未知错误'))
    }
  },
  error => {
    console.error('Response Interceptor Error:', error)
    // 修复AxiosError处理，确保返回正确的错误对象
    if (error instanceof Error) {
      return Promise.reject(error)
    } else {
      return Promise.reject(new Error('未知的响应错误'))
    }

    // 处理不同类型的网络错误
    if (error.code === 'ECONNABORTED') {
      return Promise.reject(new Error('请求超时，请检查网络连接'))
    } else if (error.response) {
      const { status, data } = error.response
      let message = '服务器错误'

      switch (status) {
        case 400:
          message = data?.message || '请求参数错误'
          break
        case 401:
          message = '未授权访问'
          break
        case 403:
          message = '禁止访问'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 413:
          message = '文件大小超过限制'
          break
        case 500:
          message = data?.message || '服务器内部错误'
          break
        case 502:
          message = '网关错误'
          break
        case 503:
          message = '服务暂时不可用'
          break
        case 504:
          message = '网关超时'
          break
        default:
          message = data?.message || `服务器错误 (${status})`
      }

      return Promise.reject(new Error(message))
    } else if (error.request) {
      // 请求已发出但没有收到响应
      return Promise.reject(new Error('网络连接失败，请检查网络设置'))
    } else {
      // 其他错误
      return Promise.reject(new Error(error.message || '未知错误'))
    }
  }
)

export default request