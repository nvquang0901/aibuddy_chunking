import { useState, useCallback } from 'react'
import { Upload, FileText, X, CheckCircle, AlertCircle, Loader2 } from 'lucide-react'
import { cn } from '../lib/utils'
import { booksApi } from '../services/api'

interface UploadFile {
  file: File
  status: 'pending' | 'uploading' | 'success' | 'error'
  progress: number
  bookId?: string
  jobId?: string
  error?: string
}

export default function UploadPage() {
  const [files, setFiles] = useState<UploadFile[]>([])
  const [strategy, setStrategy] = useState('hybrid')
  const [isDragging, setIsDragging] = useState(false)
  const [isUploading, setIsUploading] = useState(false)

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    const droppedFiles = Array.from(e.dataTransfer.files).filter(
      (file) => file.type === 'application/pdf'
    )
    const newFiles: UploadFile[] = droppedFiles.map((file) => ({
      file,
      status: 'pending',
      progress: 0,
    }))
    setFiles((prev) => [...prev, ...newFiles])
  }, [])

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const selectedFiles = Array.from(e.target.files).filter(
        (file) => file.type === 'application/pdf'
      )
      const newFiles: UploadFile[] = selectedFiles.map((file) => ({
        file,
        status: 'pending',
        progress: 0,
      }))
      setFiles((prev) => [...prev, ...newFiles])
    }
  }

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index))
  }

  const uploadFiles = async () => {
    setIsUploading(true)
    const pendingFiles = files.filter((f) => f.status === 'pending')

    for (let i = 0; i < pendingFiles.length; i++) {
      const fileIndex = files.findIndex((f) => f.file === pendingFiles[i].file)

      // Set uploading status
      setFiles((prev) =>
        prev.map((f, idx) =>
          idx === fileIndex ? { ...f, status: 'uploading', progress: 30 } : f
        )
      )

      try {
        const response = await booksApi.upload(pendingFiles[i].file, { strategy })

        setFiles((prev) =>
          prev.map((f, idx) =>
            idx === fileIndex
              ? {
                  ...f,
                  status: 'success',
                  progress: 100,
                  bookId: response.data.book_id,
                  jobId: response.data.job_id,
                }
              : f
          )
        )
      } catch (error: any) {
        setFiles((prev) =>
          prev.map((f, idx) =>
            idx === fileIndex
              ? {
                  ...f,
                  status: 'error',
                  progress: 0,
                  error: error.response?.data?.detail || 'Upload failed',
                }
              : f
          )
        )
      }
    }

    setIsUploading(false)
  }

  const pendingCount = files.filter((f) => f.status === 'pending').length
  const successCount = files.filter((f) => f.status === 'success').length

  return (
    <div className="max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
        Upload sách
      </h1>

      {/* Strategy Selection */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Chunking Strategy
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { id: 'hybrid', name: 'Hybrid', desc: 'Cấu trúc + Ngữ nghĩa' },
            { id: 'semantic', name: 'Semantic', desc: 'Dựa trên embedding' },
            { id: 'agentic', name: 'Agentic', desc: 'LLM-powered' },
            { id: 'recursive', name: 'Recursive', desc: 'Phân cấp nhanh' },
          ].map((s) => (
            <button
              key={s.id}
              onClick={() => setStrategy(s.id)}
              disabled={isUploading}
              className={cn(
                'p-4 rounded-lg border-2 text-left transition-colors',
                strategy === s.id
                  ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                  : 'border-gray-200 dark:border-gray-700 hover:border-primary-300',
                isUploading && 'opacity-50 cursor-not-allowed'
              )}
            >
              <div className="font-medium text-gray-900 dark:text-white">
                {s.name}
              </div>
              <div className="text-sm text-gray-500 dark:text-gray-400">
                {s.desc}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!isUploading) setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={isUploading ? undefined : handleDrop}
        className={cn(
          'card border-2 border-dashed text-center cursor-pointer transition-colors',
          isDragging
            ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
            : 'border-gray-300 dark:border-gray-600 hover:border-primary-400',
          isUploading && 'opacity-50 cursor-not-allowed'
        )}
      >
        <label className={cn('cursor-pointer block py-12', isUploading && 'cursor-not-allowed')}>
          <Upload className="w-12 h-12 mx-auto text-gray-400 mb-4" />
          <p className="text-lg font-medium text-gray-700 dark:text-gray-300 mb-2">
            Kéo thả file PDF vào đây
          </p>
          <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
            hoặc click để chọn file (tối đa 100MB)
          </p>
          <input
            type="file"
            accept=".pdf"
            multiple
            onChange={handleFileSelect}
            disabled={isUploading}
            className="hidden"
          />
        </label>
      </div>

      {/* File List */}
      {files.length > 0 && (
        <div className="card mt-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
              Files ({files.length}) {successCount > 0 && <span className="text-green-500">- {successCount} thành công</span>}
            </h2>
            <button
              onClick={uploadFiles}
              disabled={pendingCount === 0 || isUploading}
              className="btn btn-primary disabled:opacity-50 flex items-center gap-2"
            >
              {isUploading && <Loader2 className="w-4 h-4 animate-spin" />}
              {isUploading ? 'Đang upload...' : `Upload ${pendingCount > 0 ? pendingCount : 'tất cả'} file`}
            </button>
          </div>
          <div className="space-y-3">
            {files.map((f, index) => (
              <div
                key={index}
                className="flex items-center gap-4 p-3 bg-gray-50 dark:bg-gray-700 rounded-lg"
              >
                <FileText className="w-8 h-8 text-gray-400 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-900 dark:text-white truncate">
                    {f.file.name}
                  </p>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    {(f.file.size / 1024 / 1024).toFixed(2)} MB
                    {f.jobId && (
                      <span className="ml-2 text-primary-500">
                        Job: {f.jobId.slice(0, 8)}...
                      </span>
                    )}
                  </p>
                  {f.status === 'uploading' && (
                    <div className="mt-2 h-2 bg-gray-200 dark:bg-gray-600 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-primary-500 transition-all animate-pulse"
                        style={{ width: `${f.progress}%` }}
                      />
                    </div>
                  )}
                  {f.error && (
                    <p className="text-sm text-red-500 mt-1">{f.error}</p>
                  )}
                </div>
                {f.status === 'uploading' && (
                  <Loader2 className="w-5 h-5 text-primary-500 animate-spin flex-shrink-0" />
                )}
                {f.status === 'success' && (
                  <CheckCircle className="w-5 h-5 text-green-500 flex-shrink-0" />
                )}
                {f.status === 'error' && (
                  <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0" />
                )}
                {f.status === 'pending' && (
                  <button
                    onClick={() => removeFile(index)}
                    className="p-1 hover:bg-gray-200 dark:hover:bg-gray-600 rounded flex-shrink-0"
                  >
                    <X className="w-5 h-5 text-gray-500" />
                  </button>
                )}
              </div>
            ))}
          </div>

          {/* Clear completed */}
          {successCount > 0 && !isUploading && (
            <button
              onClick={() => setFiles((prev) => prev.filter((f) => f.status !== 'success'))}
              className="mt-4 text-sm text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            >
              Xóa file đã upload thành công
            </button>
          )}
        </div>
      )}
    </div>
  )
}
