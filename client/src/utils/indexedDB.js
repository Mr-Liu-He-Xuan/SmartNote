// IndexedDB 封装，用于本地存储笔记数据
class IndexedDBManager {
  constructor() {
    this.dbName = 'SmartNoteDB'
    this.version = 1
    this.storeName = 'notes'
    this.db = null
  }

  // 初始化数据库
  async init() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(this.dbName, this.version)

      request.onerror = () => {
        console.error('IndexedDB error:', request.error)
        reject(request.error)
      }

      request.onsuccess = () => {
        this.db = request.result
        resolve(this.db)
      }

      request.onupgradeneeded = (event) => {
        const db = event.target.result
        if (!db.objectStoreNames.contains(this.storeName)) {
          const store = db.createObjectStore(this.storeName, { keyPath: 'id' })
          store.createIndex('filename', 'filename', { unique: false })
          store.createIndex('createdAt', 'createdAt', { unique: false })
          store.createIndex('updatedAt', 'updatedAt', { unique: false })
        }
      }
    })
  }

  // 保存或更新笔记
  async saveNote(noteData) {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db.transaction([this.storeName], 'readwrite')
      const store = transaction.objectStore(this.storeName)

      const now = new Date().toISOString()
      const note = {
        ...noteData,
        id: noteData.id || Date.now().toString(),
        createdAt: noteData.createdAt || now,
        updatedAt: now
      }

      const request = store.put(note)

      request.onsuccess = () => {
        resolve(note.id)
      }

      request.onerror = () => {
        console.error('Save note error:', request.error)
        reject(request.error)
      }
    })
  }

  // 获取笔记
  async getNote(id) {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db.transaction([this.storeName], 'readonly')
      const store = transaction.objectStore(this.storeName)
      const request = store.get(id)

      request.onsuccess = () => {
        resolve(request.result || null)
      }

      request.onerror = () => {
        console.error('Get note error:', request.error)
        reject(request.error)
      }
    })
  }

  // 获取所有笔记
  async getAllNotes() {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db.transaction([this.storeName], 'readonly')
      const store = transaction.objectStore(this.storeName)
      const request = store.getAll()

      request.onsuccess = () => {
        resolve(request.result || [])
      }

      request.onerror = () => {
        console.error('Get all notes error:', request.error)
        reject(request.error)
      }
    })
  }

  // 删除笔记
  async deleteNote(id) {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db.transaction([this.storeName], 'readwrite')
      const store = transaction.objectStore(this.storeName)
      const request = store.delete(id)

      request.onsuccess = () => {
        resolve(true)
      }

      request.onerror = () => {
        console.error('Delete note error:', request.error)
        reject(request.error)
      }
    })
  }
}

// 创建单例实例
const dbManager = new IndexedDBManager()
export default dbManager