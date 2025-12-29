import { useState, useRef, useEffect } from 'react'
import { Send, Bot, User, BookOpen, Loader2 } from 'lucide-react'
import { cn } from '../lib/utils'
import { chatApi, hierarchyApi } from '../services/api'

interface Citation {
  chunk_id: string
  content: string
  score: number
  series_code: string
  grade_number: number
  book_title?: string
  chapter_title?: string
  section_title?: string
}

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  metrics?: {
    retrieval_time_ms: number
    generation_time_ms: number
    total_time_ms: number
  }
}

interface Series {
  id: string
  code: string
  name: string
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [provider, setProvider] = useState('openai')
  const [series, setSeries] = useState<Series[]>([])
  const [selectedSeries, setSelectedSeries] = useState('')
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isLoading) return

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input,
    }

    setMessages((prev) => [...prev, userMessage])
    setInput('')
    setIsLoading(true)

    try {
      const response = await chatApi.send({
        question: input,
        provider: provider as any,
        series_id: selectedSeries || undefined,
        top_k: 5,
        expand_context: true,
      })

      const data = response.data
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: data.answer,
        citations: data.citations,
        metrics: {
          retrieval_time_ms: data.retrieval_time_ms,
          generation_time_ms: data.generation_time_ms,
          total_time_ms: data.total_time_ms,
        },
      }
      setMessages((prev) => [...prev, assistantMessage])
    } catch (error: any) {
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: `Xin lỗi, đã xảy ra lỗi: ${error.response?.data?.detail || error.message}`,
      }
      setMessages((prev) => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto h-[calc(100vh-10rem)] flex flex-col">
      <div className="flex items-center justify-between mb-4 flex-wrap gap-4">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
          Hỏi đáp AI
        </h1>
        <div className="flex items-center gap-4 flex-wrap">
          <div className="flex items-center gap-2">
            <label className="text-sm text-gray-600 dark:text-gray-400">
              Bộ sách:
            </label>
            <select
              value={selectedSeries}
              onChange={(e) => setSelectedSeries(e.target.value)}
              className="input w-auto"
            >
              <option value="">Tất cả</option>
              {series.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm text-gray-600 dark:text-gray-400">
              LLM:
            </label>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              className="input w-auto"
            >
              <option value="openai">OpenAI</option>
              <option value="gemini">Gemini</option>
              <option value="claude">Claude</option>
              <option value="ollama">Ollama</option>
            </select>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto card mb-4">
        {messages.length === 0 ? (
          <div className="h-full flex items-center justify-center text-gray-500 dark:text-gray-400">
            <div className="text-center">
              <Bot className="w-12 h-12 mx-auto mb-4 opacity-50" />
              <p>Đặt câu hỏi về nội dung sách</p>
              <p className="text-sm mt-2">
                Ví dụ: "Machine Learning là gì?", "Tóm tắt chương 1 sách TTNT lớp 10"
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={cn(
                  'flex gap-3',
                  message.role === 'user' ? 'justify-end' : 'justify-start'
                )}
              >
                {message.role === 'assistant' && (
                  <div className="p-2 bg-primary-100 dark:bg-primary-900 rounded-full h-fit flex-shrink-0">
                    <Bot className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                  </div>
                )}
                <div
                  className={cn(
                    'max-w-[80%] rounded-lg p-4',
                    message.role === 'user'
                      ? 'bg-primary-600 text-white'
                      : 'bg-gray-100 dark:bg-gray-700 text-gray-900 dark:text-white'
                  )}
                >
                  <p className="whitespace-pre-wrap">{message.content}</p>

                  {/* Citations */}
                  {message.citations && message.citations.length > 0 && (
                    <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-600">
                      <p className="text-sm font-medium mb-2 opacity-75">
                        Nguồn tham khảo ({message.citations.length}):
                      </p>
                      <div className="space-y-2 max-h-40 overflow-y-auto">
                        {message.citations.map((citation, i) => (
                          <div
                            key={i}
                            className="flex items-start gap-2 text-sm opacity-75"
                          >
                            <BookOpen className="w-4 h-4 mt-0.5 flex-shrink-0" />
                            <div className="min-w-0">
                              <span className="font-medium">
                                [{i + 1}] {citation.series_code} Lớp {citation.grade_number}
                                {citation.chapter_title && ` - ${citation.chapter_title}`}
                              </span>
                              <p className="text-xs mt-1 truncate">{citation.content}</p>
                              <span className="text-xs opacity-50">
                                Điểm: {(citation.score * 100).toFixed(0)}%
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Metrics */}
                  {message.metrics && (
                    <div className="mt-2 text-xs opacity-50">
                      Tìm kiếm: {message.metrics.retrieval_time_ms.toFixed(0)}ms |
                      Trả lời: {message.metrics.generation_time_ms.toFixed(0)}ms |
                      Tổng: {message.metrics.total_time_ms.toFixed(0)}ms
                    </div>
                  )}
                </div>
                {message.role === 'user' && (
                  <div className="p-2 bg-gray-200 dark:bg-gray-600 rounded-full h-fit flex-shrink-0">
                    <User className="w-5 h-5 text-gray-600 dark:text-gray-300" />
                  </div>
                )}
              </div>
            ))}
            {isLoading && (
              <div className="flex gap-3">
                <div className="p-2 bg-primary-100 dark:bg-primary-900 rounded-full h-fit">
                  <Bot className="w-5 h-5 text-primary-600 dark:text-primary-400" />
                </div>
                <div className="bg-gray-100 dark:bg-gray-700 rounded-lg p-4">
                  <div className="flex items-center gap-2 text-gray-500">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Đang tìm kiếm và tạo câu trả lời...</span>
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="flex gap-4">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Nhập câu hỏi của bạn..."
          className="input flex-1"
          disabled={isLoading}
        />
        <button
          type="submit"
          className="btn btn-primary flex items-center gap-2"
          disabled={isLoading || !input.trim()}
        >
          {isLoading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
        </button>
      </form>
    </div>
  )
}
