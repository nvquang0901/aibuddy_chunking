import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
api.interceptors.request.use(
  (config) => {
    // Add any auth headers here if needed
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Handle errors globally
    console.error('API Error:', error.response?.data || error.message)
    return Promise.reject(error)
  }
)

// Health
export const healthApi = {
  check: () => api.get('/health'),
  ready: () => api.get('/health/ready'),
  live: () => api.get('/health/live'),
}

// Books
export const booksApi = {
  list: (params?: { series_id?: string; grade_id?: string; status?: string; skip?: number; limit?: number }) =>
    api.get('/books', { params }),
  get: (id: string) => api.get(`/books/${id}`),
  upload: (file: File, data: { series_code?: string; grade?: number; book_type?: string; strategy?: string }) => {
    const formData = new FormData()
    formData.append('file', file)
    if (data.series_code) formData.append('series_code', data.series_code)
    if (data.grade) formData.append('grade', data.grade.toString())
    if (data.book_type) formData.append('book_type', data.book_type)
    if (data.strategy) formData.append('strategy', data.strategy)
    return api.post('/books/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  uploadBatch: (files: File[], strategy?: string) => {
    const formData = new FormData()
    files.forEach((file) => formData.append('files', file))
    if (strategy) formData.append('strategy', strategy)
    return api.post('/books/upload/batch', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  delete: (id: string) => api.delete(`/books/${id}`),
  reprocess: (id: string, data: { strategy: string }) => api.post(`/books/${id}/reprocess`, data),
}

// Hierarchy
export const hierarchyApi = {
  listSeries: () => api.get('/hierarchy/series'),
  getSeries: (id: string) => api.get(`/hierarchy/series/${id}`),
  listSeriesGrades: (seriesId: string) => api.get(`/hierarchy/series/${seriesId}/grades`),
  getGrade: (id: string) => api.get(`/hierarchy/grades/${id}`),
  listGradeBooks: (gradeId: string) => api.get(`/hierarchy/grades/${gradeId}/books`),
  listBookChapters: (bookId: string) => api.get(`/hierarchy/books/${bookId}/chapters`),
  getChapter: (id: string) => api.get(`/hierarchy/chapters/${id}`),
  listChapterSections: (chapterId: string) => api.get(`/hierarchy/chapters/${chapterId}/sections`),
  getSection: (id: string) => api.get(`/hierarchy/sections/${id}`),
  listSectionChunks: (sectionId: string, params?: { version?: number; include_inactive?: boolean }) =>
    api.get(`/hierarchy/sections/${sectionId}/chunks`, { params }),
}

// Jobs
export const jobsApi = {
  list: (params?: { status?: string; book_id?: string; skip?: number; limit?: number }) =>
    api.get('/jobs', { params }),
  get: (id: string) => api.get(`/jobs/${id}`),
  cancel: (id: string) => api.post(`/jobs/${id}/cancel`),
}

// Search
export const searchApi = {
  search: (params: {
    q: string
    level?: string
    series_id?: string
    grade_id?: string
    book_id?: string
    chapter_id?: string
    strategy?: string
    limit?: number
  }) => api.get('/search', { params }),
  getSummary: (level: string, entityId: string, length?: string) =>
    api.get(`/search/summary/${level}/${entityId}`, { params: { length } }),
  rechunk: (data: {
    scope: string
    target_id: string
    new_strategy: string
    keep_old_versions?: boolean
  }) => api.post('/search/rechunk', null, { params: data }),
}

// Chat
export const chatApi = {
  send: (data: {
    question: string
    series_id?: string
    grade_id?: string
    book_id?: string
    provider?: string
    model?: string
    temperature?: number
    max_tokens?: number
    top_k?: number
    expand_context?: boolean
  }) => api.post('/chat', data),
  stream: (data: {
    question: string
    series_id?: string
    grade_id?: string
    book_id?: string
    provider?: string
    model?: string
  }) => {
    return fetch(`${API_BASE_URL}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
  },
  listProviders: () => api.get('/chat/providers'),
}

// Entities
export const entitiesApi = {
  search: (params: { name: string; entity_type?: string; limit?: number }) =>
    api.get('/hierarchy/entities', { params }),
  getChunkEntities: (chunkId: string) => api.get(`/hierarchy/chunks/${chunkId}/entities`),
}

export default api
