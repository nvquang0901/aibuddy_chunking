import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, ChevronDown, Book, Folder, FolderOpen, Loader2, AlertCircle } from 'lucide-react'
import { cn } from '../lib/utils'
import { hierarchyApi } from '../services/api'

interface Book {
  id: string
  title: string
  book_type: string
  status: string
}

interface Grade {
  id: string
  number: number
  name: string
  books?: Book[]
}

interface Series {
  id: string
  code: string
  name: string
  description?: string
  grades?: Grade[]
}

interface TreeNodeProps {
  label: string
  children?: React.ReactNode
  icon?: React.ReactNode
  expandedIcon?: React.ReactNode
  defaultExpanded?: boolean
  href?: string
  onExpand?: () => void
  isLoading?: boolean
}

function TreeNode({
  label,
  children,
  icon,
  expandedIcon,
  defaultExpanded = false,
  href,
  onExpand,
  isLoading = false,
}: TreeNodeProps) {
  const [expanded, setExpanded] = useState(defaultExpanded)
  const hasChildren = Boolean(children)

  const handleClick = () => {
    if (hasChildren || onExpand) {
      setExpanded(!expanded)
      if (!expanded && onExpand) {
        onExpand()
      }
    }
  }

  const content = (
    <div
      className={cn(
        'flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer',
        'hover:bg-gray-100 dark:hover:bg-gray-700',
        href && 'text-primary-600 dark:text-primary-400'
      )}
      onClick={handleClick}
    >
      {(hasChildren || onExpand) && (
        <span className="w-4 h-4">
          {isLoading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : expanded ? (
            <ChevronDown className="w-4 h-4" />
          ) : (
            <ChevronRight className="w-4 h-4" />
          )}
        </span>
      )}
      {!hasChildren && !onExpand && <span className="w-4" />}
      {expanded ? expandedIcon || icon : icon}
      <span className="font-medium">{label}</span>
    </div>
  )

  return (
    <div>
      {href ? <Link to={href}>{content}</Link> : content}
      {(hasChildren || onExpand) && expanded && <div className="ml-6">{children}</div>}
    </div>
  )
}

export default function LibraryPage() {
  const [series, setSeries] = useState<Series[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [loadingGrades, setLoadingGrades] = useState<Record<string, boolean>>({})
  const [loadingBooks, setLoadingBooks] = useState<Record<string, boolean>>({})

  // Load series on mount
  useEffect(() => {
    const loadSeries = async () => {
      try {
        setLoading(true)
        const response = await hierarchyApi.listSeries()
        setSeries(response.data)
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Không thể tải danh sách bộ sách')
      } finally {
        setLoading(false)
      }
    }
    loadSeries()
  }, [])

  const loadGradesForSeries = async (seriesId: string) => {
    if (loadingGrades[seriesId]) return

    // Check if already loaded
    const existingSeries = series.find(s => s.id === seriesId)
    if (existingSeries?.grades) return

    try {
      setLoadingGrades(prev => ({ ...prev, [seriesId]: true }))
      const response = await hierarchyApi.listSeriesGrades(seriesId)
      setSeries(prev => prev.map(s =>
        s.id === seriesId ? { ...s, grades: response.data } : s
      ))
    } catch (err) {
      console.error('Failed to load grades:', err)
    } finally {
      setLoadingGrades(prev => ({ ...prev, [seriesId]: false }))
    }
  }

  const loadBooksForGrade = async (seriesId: string, gradeId: string) => {
    if (loadingBooks[gradeId]) return

    // Check if already loaded
    const existingSeries = series.find(s => s.id === seriesId)
    const existingGrade = existingSeries?.grades?.find(g => g.id === gradeId)
    if (existingGrade?.books) return

    try {
      setLoadingBooks(prev => ({ ...prev, [gradeId]: true }))
      const response = await hierarchyApi.listGradeBooks(gradeId)
      setSeries(prev => prev.map(s =>
        s.id === seriesId
          ? {
              ...s,
              grades: s.grades?.map(g =>
                g.id === gradeId ? { ...g, books: response.data } : g
              )
            }
          : s
      ))
    } catch (err) {
      console.error('Failed to load books:', err)
    } finally {
      setLoadingBooks(prev => ({ ...prev, [gradeId]: false }))
    }
  }

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
          Thư viện sách
        </h1>
        <div className="card flex items-center justify-center py-12">
          <Loader2 className="w-8 h-8 animate-spin text-primary-600" />
          <span className="ml-2 text-gray-500">Đang tải...</span>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="max-w-4xl mx-auto">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
          Thư viện sách
        </h1>
        <div className="card bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
          <div className="flex items-center gap-3 text-red-600 dark:text-red-400">
            <AlertCircle className="w-5 h-5" />
            <span>{error}</span>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
        Thư viện sách
      </h1>

      <div className="card">
        {series.length === 0 ? (
          <div className="text-center py-8 text-gray-500 dark:text-gray-400">
            <Folder className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>Chưa có bộ sách nào</p>
          </div>
        ) : (
          <div className="space-y-1">
            {series.map((s) => (
              <TreeNode
                key={s.id}
                label={`${s.code} - ${s.name}`}
                icon={<Folder className="w-5 h-5 text-yellow-500" />}
                expandedIcon={<FolderOpen className="w-5 h-5 text-yellow-500" />}
                onExpand={() => loadGradesForSeries(s.id)}
                isLoading={loadingGrades[s.id]}
              >
                {s.grades && s.grades.length > 0 ? (
                  s.grades.map((grade) => (
                    <TreeNode
                      key={grade.id}
                      label={grade.name || `Lớp ${grade.number}`}
                      icon={<Folder className="w-5 h-5 text-blue-500" />}
                      expandedIcon={<FolderOpen className="w-5 h-5 text-blue-500" />}
                      onExpand={() => loadBooksForGrade(s.id, grade.id)}
                      isLoading={loadingBooks[grade.id]}
                    >
                      {grade.books && grade.books.length > 0 ? (
                        grade.books.map((book) => (
                          <TreeNode
                            key={book.id}
                            label={book.title || `Sách ${book.book_type}`}
                            icon={<Book className="w-5 h-5 text-green-500" />}
                            href={`/library/book/${book.id}`}
                          />
                        ))
                      ) : grade.books ? (
                        <div className="px-3 py-2 text-sm text-gray-500 dark:text-gray-400 italic">
                          Chưa có sách
                        </div>
                      ) : null}
                    </TreeNode>
                  ))
                ) : s.grades ? (
                  <div className="px-3 py-2 text-sm text-gray-500 dark:text-gray-400 italic">
                    Chưa có lớp nào
                  </div>
                ) : null}
              </TreeNode>
            ))}
          </div>
        )}
      </div>

      <div className="mt-6 text-center">
        <Link to="/upload" className="btn btn-primary">
          Upload sách mới
        </Link>
      </div>
    </div>
  )
}
