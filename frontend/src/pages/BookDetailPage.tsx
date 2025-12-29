import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import {
  ChevronRight,
  Book,
  FileText,
  Layers,
  RefreshCw,
  Trash2,
  Loader2,
  AlertCircle,
  ChevronDown,
} from 'lucide-react'
import { booksApi, hierarchyApi } from '../services/api'
import { cn } from '../lib/utils'

interface Section {
  id: string
  section_number: string
  title: string
  chunks_count: number
}

interface Chapter {
  id: string
  chapter_number: number
  title: string
  sections_count: number
  chunks_count: number
  sections?: Section[]
}

interface BookDetail {
  id: string
  title: string
  series_code: string
  grade_number: number
  book_type: string
  total_pages: number
  status: string
  chapters_count: number
  sections_count: number
  chunks_count: number
  summary?: string
  file_path?: string
  processing_error?: string
  created_at: string
  updated_at: string
}

export default function BookDetailPage() {
  const { bookId } = useParams()
  const navigate = useNavigate()
  const [book, setBook] = useState<BookDetail | null>(null)
  const [chapters, setChapters] = useState<Chapter[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [reprocessing, setReprocessing] = useState(false)
  const [reprocessStrategy, setReprocessStrategy] = useState('hybrid')
  const [showReprocessModal, setShowReprocessModal] = useState(false)
  const [expandedChapters, setExpandedChapters] = useState<Record<string, boolean>>({})
  const [loadingSections, setLoadingSections] = useState<Record<string, boolean>>({})

  useEffect(() => {
    const loadBook = async () => {
      if (!bookId) return

      try {
        setLoading(true)
        const [bookResponse, chaptersResponse] = await Promise.all([
          booksApi.get(bookId),
          hierarchyApi.listBookChapters(bookId),
        ])
        setBook(bookResponse.data)
        setChapters(chaptersResponse.data)
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Không thể tải thông tin sách')
      } finally {
        setLoading(false)
      }
    }
    loadBook()
  }, [bookId])

  const loadSections = async (chapterId: string) => {
    if (loadingSections[chapterId]) return

    const chapter = chapters.find(c => c.id === chapterId)
    if (chapter?.sections) return

    try {
      setLoadingSections(prev => ({ ...prev, [chapterId]: true }))
      const response = await hierarchyApi.listChapterSections(chapterId)
      setChapters(prev => prev.map(c =>
        c.id === chapterId ? { ...c, sections: response.data } : c
      ))
    } catch (err) {
      console.error('Failed to load sections:', err)
    } finally {
      setLoadingSections(prev => ({ ...prev, [chapterId]: false }))
    }
  }

  const handleDelete = async () => {
    if (!bookId || !confirm('Bạn có chắc muốn xóa sách này? Tất cả dữ liệu liên quan sẽ bị xóa vĩnh viễn.')) {
      return
    }

    try {
      setDeleting(true)
      await booksApi.delete(bookId)
      navigate('/library')
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Không thể xóa sách')
    } finally {
      setDeleting(false)
    }
  }

  const handleReprocess = async () => {
    if (!bookId) return

    try {
      setReprocessing(true)
      await booksApi.reprocess(bookId, { strategy: reprocessStrategy })
      setShowReprocessModal(false)
      // Reload book data
      const response = await booksApi.get(bookId)
      setBook(response.data)
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Không thể xử lý lại sách')
    } finally {
      setReprocessing(false)
    }
  }

  const toggleChapter = (chapterId: string) => {
    const isExpanding = !expandedChapters[chapterId]
    setExpandedChapters(prev => ({ ...prev, [chapterId]: isExpanding }))
    if (isExpanding) {
      loadSections(chapterId)
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300'
      case 'processing':
        return 'bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300'
      case 'failed':
        return 'bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300'
      default:
        return 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
    }
  }

  const getStatusText = (status: string) => {
    switch (status) {
      case 'completed':
        return 'Hoàn thành'
      case 'processing':
        return 'Đang xử lý'
      case 'failed':
        return 'Thất bại'
      case 'pending':
        return 'Chờ xử lý'
      default:
        return status
    }
  }

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto">
        <div className="card flex items-center justify-center py-12">
          <Loader2 className="w-8 h-8 animate-spin text-primary-600" />
          <span className="ml-2 text-gray-500">Đang tải...</span>
        </div>
      </div>
    )
  }

  if (error || !book) {
    return (
      <div className="max-w-4xl mx-auto">
        <div className="card bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
          <div className="flex items-center gap-3 text-red-600 dark:text-red-400">
            <AlertCircle className="w-5 h-5" />
            <span>{error || 'Không tìm thấy sách'}</span>
          </div>
          <Link to="/library" className="btn btn-secondary mt-4">
            Quay lại thư viện
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto">
      {/* Breadcrumb */}
      <nav className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400 mb-6">
        <Link to="/library" className="hover:text-primary-600">
          Thư viện
        </Link>
        <ChevronRight className="w-4 h-4" />
        <span>{book.series_code}</span>
        <ChevronRight className="w-4 h-4" />
        <span>Lớp {book.grade_number}</span>
        <ChevronRight className="w-4 h-4" />
        <span className="text-gray-900 dark:text-white">{book.title || `Sách ${book.book_type}`}</span>
      </nav>

      {/* Book Header */}
      <div className="card mb-6">
        <div className="flex items-start gap-6">
          <div className="p-4 bg-primary-100 dark:bg-primary-900 rounded-lg">
            <Book className="w-12 h-12 text-primary-600 dark:text-primary-400" />
          </div>
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">
              {book.title || `${book.series_code} Lớp ${book.grade_number} - ${book.book_type}`}
            </h1>
            {book.summary && (
              <p className="text-gray-600 dark:text-gray-400 mb-4">{book.summary}</p>
            )}
            {book.processing_error && (
              <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 rounded-lg text-red-600 dark:text-red-400 text-sm">
                <strong>Lỗi:</strong> {book.processing_error}
              </div>
            )}
            <div className="flex flex-wrap gap-4 text-sm">
              {book.total_pages > 0 && (
                <span className="px-3 py-1 bg-gray-100 dark:bg-gray-700 rounded-full">
                  {book.total_pages} trang
                </span>
              )}
              <span className="px-3 py-1 bg-gray-100 dark:bg-gray-700 rounded-full">
                {book.chapters_count} chương
              </span>
              <span className="px-3 py-1 bg-gray-100 dark:bg-gray-700 rounded-full">
                {book.sections_count} mục
              </span>
              <span className="px-3 py-1 bg-gray-100 dark:bg-gray-700 rounded-full">
                {book.chunks_count} chunks
              </span>
              <span className={cn('px-3 py-1 rounded-full', getStatusColor(book.status))}>
                {getStatusText(book.status)}
              </span>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setShowReprocessModal(true)}
              className="btn btn-secondary flex items-center gap-2"
              disabled={book.status === 'processing'}
            >
              <RefreshCw className="w-4 h-4" />
              Re-process
            </button>
            <button
              onClick={handleDelete}
              disabled={deleting}
              className="btn bg-red-100 text-red-600 hover:bg-red-200 dark:bg-red-900/30 dark:text-red-400 dark:hover:bg-red-900/50 flex items-center gap-2"
            >
              {deleting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Trash2 className="w-4 h-4" />
              )}
              Xóa
            </button>
          </div>
        </div>
      </div>

      {/* Chapters */}
      <div className="card">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Các chương ({chapters.length})
        </h2>
        {chapters.length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <FileText className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>Chưa có chương nào</p>
          </div>
        ) : (
          <div className="space-y-3">
            {chapters.map((chapter) => (
              <div key={chapter.id} className="border dark:border-gray-700 rounded-lg overflow-hidden">
                <div
                  className="p-4 bg-gray-50 dark:bg-gray-700 hover:bg-gray-100 dark:hover:bg-gray-600 transition-colors cursor-pointer"
                  onClick={() => toggleChapter(chapter.id)}
                >
                  <div className="flex items-center gap-4">
                    <div className="p-2 bg-blue-100 dark:bg-blue-900 rounded">
                      {loadingSections[chapter.id] ? (
                        <Loader2 className="w-5 h-5 text-blue-600 dark:text-blue-400 animate-spin" />
                      ) : (
                        <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                      )}
                    </div>
                    <div className="flex-1">
                      <h3 className="font-medium text-gray-900 dark:text-white">
                        Chương {chapter.chapter_number}: {chapter.title || 'Không có tiêu đề'}
                      </h3>
                      <div className="flex gap-4 mt-1 text-sm text-gray-500 dark:text-gray-400">
                        <span className="flex items-center gap-1">
                          <Layers className="w-4 h-4" />
                          {chapter.sections_count} mục
                        </span>
                        <span>{chapter.chunks_count} chunks</span>
                      </div>
                    </div>
                    <ChevronDown
                      className={cn(
                        'w-5 h-5 text-gray-400 transition-transform',
                        expandedChapters[chapter.id] && 'rotate-180'
                      )}
                    />
                  </div>
                </div>

                {/* Sections */}
                {expandedChapters[chapter.id] && (
                  <div className="border-t dark:border-gray-600">
                    {chapter.sections && chapter.sections.length > 0 ? (
                      <div className="divide-y dark:divide-gray-600">
                        {chapter.sections.map((section) => (
                          <div
                            key={section.id}
                            className="px-4 py-3 pl-16 hover:bg-gray-50 dark:hover:bg-gray-700/50"
                          >
                            <div className="flex items-center justify-between">
                              <div>
                                <span className="text-sm font-medium text-gray-900 dark:text-white">
                                  {section.section_number}. {section.title || 'Không có tiêu đề'}
                                </span>
                              </div>
                              <span className="text-xs text-gray-500 dark:text-gray-400">
                                {section.chunks_count} chunks
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : chapter.sections ? (
                      <div className="px-4 py-3 text-sm text-gray-500 dark:text-gray-400 italic text-center">
                        Chưa có mục nào
                      </div>
                    ) : (
                      <div className="px-4 py-3 flex items-center justify-center">
                        <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Reprocess Modal */}
      {showReprocessModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white dark:bg-gray-800 rounded-lg p-6 max-w-md w-full mx-4">
            <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
              Xử lý lại sách
            </h3>
            <p className="text-gray-600 dark:text-gray-400 mb-4">
              Chọn chiến lược chunking mới để xử lý lại sách này.
            </p>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Chiến lược
              </label>
              <select
                value={reprocessStrategy}
                onChange={(e) => setReprocessStrategy(e.target.value)}
                className="input"
              >
                <option value="hybrid">Hybrid (Cấu trúc + Ngữ nghĩa)</option>
                <option value="semantic">Semantic (Dựa trên embedding)</option>
                <option value="agentic">Agentic (LLM-powered)</option>
                <option value="recursive">Recursive (Phân cấp nhanh)</option>
              </select>
            </div>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setShowReprocessModal(false)}
                className="btn btn-secondary"
                disabled={reprocessing}
              >
                Hủy
              </button>
              <button
                onClick={handleReprocess}
                className="btn btn-primary flex items-center gap-2"
                disabled={reprocessing}
              >
                {reprocessing && <Loader2 className="w-4 h-4 animate-spin" />}
                Xử lý lại
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
