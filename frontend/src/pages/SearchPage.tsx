import { useState, useEffect } from 'react'
import { Search, Filter, BookOpen, Loader2 } from 'lucide-react'
import { searchApi, hierarchyApi } from '../services/api'

interface SearchResult {
  id: string
  level: string
  content: string
  score: number
  series_code?: string
  grade_number?: number
  book_title?: string
  chapter_title?: string
  section_title?: string
  semantic_topic?: string
}

interface Series {
  id: string
  code: string
  name: string
}

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [isSearching, setIsSearching] = useState(false)
  const [showFilters, setShowFilters] = useState(false)
  const [searchTime, setSearchTime] = useState(0)

  // Filter states
  const [series, setSeries] = useState<Series[]>([])
  const [selectedSeries, setSelectedSeries] = useState('')
  const [selectedGrade, setSelectedGrade] = useState('')
  const [selectedLevel, setSelectedLevel] = useState('chunk')
  const [selectedStrategy, setSelectedStrategy] = useState('')
  const [limit, setLimit] = useState(10)

  // Load series on mount
  useEffect(() => {
    const loadSeries = async () => {
      try {
        const response = await hierarchyApi.listSeries()
        setSeries(response.data)
      } catch (error) {
        console.error('Failed to load series:', error)
      }
    }
    loadSeries()
  }, [])

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return

    setIsSearching(true)
    setResults([])

    try {
      const params: any = {
        q: query,
        level: selectedLevel,
        limit,
      }

      if (selectedSeries) params.series_id = selectedSeries
      if (selectedStrategy) params.strategy = selectedStrategy

      const response = await searchApi.search(params)
      setResults(response.data.results)
      setSearchTime(response.data.search_time_ms)
    } catch (error) {
      console.error('Search failed:', error)
    } finally {
      setIsSearching(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
        Tìm kiếm
      </h1>

      {/* Search Form */}
      <form onSubmit={handleSearch} className="card mb-6">
        <div className="flex gap-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Nhập từ khóa hoặc câu hỏi..."
              className="input pl-10"
            />
          </div>
          <button
            type="button"
            onClick={() => setShowFilters(!showFilters)}
            className={`btn ${showFilters ? 'btn-primary' : 'btn-secondary'}`}
          >
            <Filter className="w-5 h-5" />
          </button>
          <button type="submit" className="btn btn-primary flex items-center gap-2" disabled={isSearching}>
            {isSearching && <Loader2 className="w-4 h-4 animate-spin" />}
            {isSearching ? 'Đang tìm...' : 'Tìm kiếm'}
          </button>
        </div>

        {/* Filters */}
        {showFilters && (
          <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Bộ sách
                </label>
                <select
                  className="input"
                  value={selectedSeries}
                  onChange={(e) => setSelectedSeries(e.target.value)}
                >
                  <option value="">Tất cả</option>
                  {series.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} - {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Lớp
                </label>
                <select
                  className="input"
                  value={selectedGrade}
                  onChange={(e) => setSelectedGrade(e.target.value)}
                >
                  <option value="">Tất cả</option>
                  {Array.from({ length: 12 }, (_, i) => (
                    <option key={i + 1} value={i + 1}>
                      Lớp {i + 1}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Mức độ
                </label>
                <select
                  className="input"
                  value={selectedLevel}
                  onChange={(e) => setSelectedLevel(e.target.value)}
                >
                  <option value="chunk">Chi tiết (Chunk)</option>
                  <option value="section">Mục</option>
                  <option value="chapter">Chương</option>
                  <option value="book">Sách</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                  Strategy
                </label>
                <select
                  className="input"
                  value={selectedStrategy}
                  onChange={(e) => setSelectedStrategy(e.target.value)}
                >
                  <option value="">Tất cả</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="semantic">Semantic</option>
                  <option value="agentic">Agentic</option>
                  <option value="recursive">Recursive</option>
                </select>
              </div>
            </div>
            <div className="mt-4">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Số kết quả: {limit}
              </label>
              <input
                type="range"
                min="5"
                max="50"
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="w-full"
              />
            </div>
          </div>
        )}
      </form>

      {/* Results */}
      {results.length > 0 && (
        <div className="space-y-4">
          <p className="text-sm text-gray-600 dark:text-gray-400">
            Tìm thấy {results.length} kết quả trong {searchTime.toFixed(0)}ms
          </p>
          {results.map((result) => (
            <div key={result.id} className="card hover:shadow-lg transition-shadow">
              <div className="flex items-start gap-4">
                <div className="p-2 bg-primary-100 dark:bg-primary-900 rounded-lg flex-shrink-0">
                  <BookOpen className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-sm text-gray-500 dark:text-gray-400 mb-1 flex flex-wrap gap-1">
                    {result.series_code && <span className="bg-blue-100 dark:bg-blue-900 px-2 py-0.5 rounded">{result.series_code}</span>}
                    {result.grade_number && <span className="bg-green-100 dark:bg-green-900 px-2 py-0.5 rounded">Lớp {result.grade_number}</span>}
                    {result.chapter_title && <span>&gt; {result.chapter_title}</span>}
                    {result.section_title && <span>&gt; {result.section_title}</span>}
                  </div>
                  <p className="text-gray-900 dark:text-white whitespace-pre-wrap">{result.content}</p>
                  <div className="mt-2 flex items-center gap-4 text-sm">
                    <span className="text-primary-600 dark:text-primary-400 font-medium">
                      Độ phù hợp: {(result.score * 100).toFixed(0)}%
                    </span>
                    {result.semantic_topic && (
                      <span className="text-gray-500 dark:text-gray-400">
                        Topic: {result.semantic_topic}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {query && results.length === 0 && !isSearching && (
        <div className="text-center text-gray-500 dark:text-gray-400 py-12">
          <Search className="w-12 h-12 mx-auto mb-4 opacity-50" />
          <p>Không tìm thấy kết quả phù hợp</p>
          <p className="text-sm mt-2">Thử thay đổi từ khóa hoặc bộ lọc</p>
        </div>
      )}
    </div>
  )
}
