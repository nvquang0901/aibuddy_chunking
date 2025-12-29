import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Upload, Library, Search, MessageSquare, Loader2 } from 'lucide-react'
import { hierarchyApi, booksApi, healthApi } from '../services/api'

const features = [
  {
    name: 'Upload sách',
    description: 'Tải lên file PDF sách giáo khoa để xử lý và lưu trữ',
    href: '/upload',
    icon: Upload,
  },
  {
    name: 'Thư viện',
    description: 'Quản lý và duyệt các sách đã upload theo cấu trúc phân cấp',
    href: '/library',
    icon: Library,
  },
  {
    name: 'Tìm kiếm',
    description: 'Tìm kiếm nội dung theo ngữ nghĩa trong toàn bộ thư viện',
    href: '/search',
    icon: Search,
  },
  {
    name: 'Hỏi đáp AI',
    description: 'Đặt câu hỏi và nhận câu trả lời từ nội dung sách',
    href: '/chat',
    icon: MessageSquare,
  },
]

interface Stats {
  series_count: number
  books_count: number
  chapters_count: number
  chunks_count: number
}

export default function HomePage() {
  const [stats, setStats] = useState<Stats>({
    series_count: 0,
    books_count: 0,
    chapters_count: 0,
    chunks_count: 0,
  })
  const [loading, setLoading] = useState(true)
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'offline'>('checking')

  useEffect(() => {
    const loadStats = async () => {
      try {
        setLoading(true)

        // Check API health
        try {
          await healthApi.check()
          setApiStatus('online')
        } catch {
          setApiStatus('offline')
          return
        }

        // Load series count
        const seriesResponse = await hierarchyApi.listSeries()
        const seriesCount = seriesResponse.data.length

        // Load books with stats
        const booksResponse = await booksApi.list({ limit: 1000 })
        const books = booksResponse.data.items || []
        const booksCount = booksResponse.data.total || books.length

        // Calculate chapters and chunks from books
        let chaptersCount = 0
        let chunksCount = 0
        for (const book of books) {
          chaptersCount += book.chapters_count || 0
          chunksCount += book.chunks_count || 0
        }

        setStats({
          series_count: seriesCount,
          books_count: booksCount,
          chapters_count: chaptersCount,
          chunks_count: chunksCount,
        })
      } catch (err) {
        console.error('Failed to load stats:', err)
      } finally {
        setLoading(false)
      }
    }

    loadStats()
  }, [])

  return (
    <div className="max-w-4xl mx-auto">
      <div className="text-center mb-12">
        <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-4">
          Book Chunking System
        </h1>
        <p className="text-lg text-gray-600 dark:text-gray-400">
          Hệ thống xử lý và hỏi đáp sách giáo khoa tiếng Việt với AI
        </p>
        {apiStatus === 'checking' && (
          <div className="mt-4 inline-flex items-center gap-2 text-gray-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Đang kiểm tra kết nối...</span>
          </div>
        )}
        {apiStatus === 'online' && (
          <div className="mt-4 inline-flex items-center gap-2 text-green-600 dark:text-green-400">
            <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
            <span>API đang hoạt động</span>
          </div>
        )}
        {apiStatus === 'offline' && (
          <div className="mt-4 inline-flex items-center gap-2 text-red-600 dark:text-red-400">
            <span className="w-2 h-2 bg-red-500 rounded-full" />
            <span>Không thể kết nối đến API</span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {features.map((feature) => (
          <Link
            key={feature.name}
            to={feature.href}
            className="card hover:shadow-lg transition-shadow"
          >
            <div className="flex items-center gap-4 mb-4">
              <div className="p-3 bg-primary-100 dark:bg-primary-900 rounded-lg">
                <feature.icon className="w-6 h-6 text-primary-600 dark:text-primary-400" />
              </div>
              <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                {feature.name}
              </h2>
            </div>
            <p className="text-gray-600 dark:text-gray-400">
              {feature.description}
            </p>
          </Link>
        ))}
      </div>

      <div className="mt-12 card">
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white mb-4">
          Thống kê
        </h2>
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-primary-600" />
            <span className="ml-2 text-gray-500">Đang tải...</span>
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="text-center p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
              <div className="text-2xl font-bold text-primary-600">{stats.series_count}</div>
              <div className="text-sm text-gray-600 dark:text-gray-400">Bộ sách</div>
            </div>
            <div className="text-center p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
              <div className="text-2xl font-bold text-primary-600">{stats.books_count}</div>
              <div className="text-sm text-gray-600 dark:text-gray-400">Sách</div>
            </div>
            <div className="text-center p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
              <div className="text-2xl font-bold text-primary-600">{stats.chapters_count}</div>
              <div className="text-sm text-gray-600 dark:text-gray-400">Chương</div>
            </div>
            <div className="text-center p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
              <div className="text-2xl font-bold text-primary-600">{stats.chunks_count}</div>
              <div className="text-sm text-gray-600 dark:text-gray-400">Chunks</div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
