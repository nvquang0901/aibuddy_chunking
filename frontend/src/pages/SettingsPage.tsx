import { useState, useEffect } from 'react'
import { Save, Eye, EyeOff, CheckCircle, XCircle, Loader2 } from 'lucide-react'
import { chatApi } from '../services/api'

interface Provider {
  name: string
  available: boolean
  models: string[]
}

export default function SettingsPage() {
  const [showKeys, setShowKeys] = useState<Record<string, boolean>>({})
  const [providers, setProviders] = useState<Provider[]>([])
  const [loadingProviders, setLoadingProviders] = useState(true)
  const [saving, setSaving] = useState(false)
  const [settings, setSettings] = useState({
    openaiApiKey: '',
    googleApiKey: '',
    anthropicApiKey: '',
    ollamaBaseUrl: 'http://localhost:11434',
    defaultProvider: 'openai',
    defaultModel: 'gpt-4o-mini',
    defaultChunkingStrategy: 'hybrid',
    chunkSizeMin: 300,
    chunkSizeMax: 800,
    chunkOverlap: 100,
    cleanupEnabled: true,
    cleanupDays: 30,
  })

  // Load providers on mount
  useEffect(() => {
    const loadProviders = async () => {
      try {
        setLoadingProviders(true)
        const response = await chatApi.listProviders()
        setProviders(response.data)
      } catch (err) {
        console.error('Failed to load providers:', err)
      } finally {
        setLoadingProviders(false)
      }
    }
    loadProviders()
  }, [])

  // Load settings from localStorage
  useEffect(() => {
    const savedSettings = localStorage.getItem('book-chunking-settings')
    if (savedSettings) {
      try {
        setSettings({ ...settings, ...JSON.parse(savedSettings) })
      } catch {
        // Ignore parse errors
      }
    }
  }, [])

  const toggleShowKey = (key: string) => {
    setShowKeys((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      // Save to localStorage (API keys should be set in backend .env)
      const settingsToSave = {
        defaultProvider: settings.defaultProvider,
        defaultModel: settings.defaultModel,
        defaultChunkingStrategy: settings.defaultChunkingStrategy,
        chunkSizeMin: settings.chunkSizeMin,
        chunkSizeMax: settings.chunkSizeMax,
        chunkOverlap: settings.chunkOverlap,
        cleanupEnabled: settings.cleanupEnabled,
        cleanupDays: settings.cleanupDays,
      }
      localStorage.setItem('book-chunking-settings', JSON.stringify(settingsToSave))
      alert('Cài đặt đã được lưu!')
    } catch {
      alert('Không thể lưu cài đặt')
    } finally {
      setSaving(false)
    }
  }

  const getProviderStatus = (name: string) => {
    const provider = providers.find(p => p.name.toLowerCase() === name.toLowerCase())
    return provider?.available ?? false
  }

  const getProviderModels = (name: string) => {
    const provider = providers.find(p => p.name.toLowerCase() === name.toLowerCase())
    return provider?.models ?? []
  }

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
        Cài đặt
      </h1>

      {/* LLM Providers Status */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Trạng thái LLM Providers
        </h2>
        {loadingProviders ? (
          <div className="flex items-center gap-2 text-gray-500">
            <Loader2 className="w-5 h-5 animate-spin" />
            <span>Đang kiểm tra...</span>
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {['openai', 'gemini', 'claude', 'ollama'].map((name) => (
              <div
                key={name}
                className="p-3 rounded-lg border dark:border-gray-700 flex items-center gap-2"
              >
                {getProviderStatus(name) ? (
                  <CheckCircle className="w-5 h-5 text-green-500" />
                ) : (
                  <XCircle className="w-5 h-5 text-red-500" />
                )}
                <span className="font-medium capitalize">{name}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* LLM Providers Configuration */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Cấu hình LLM
        </h2>
        <p className="text-sm text-gray-500 dark:text-gray-400 mb-4">
          API keys được cấu hình trong file .env của backend. Các cài đặt dưới đây là mặc định cho giao diện.
        </p>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              OpenAI API Key (chỉ hiển thị)
            </label>
            <div className="relative">
              <input
                type={showKeys.openai ? 'text' : 'password'}
                value={settings.openaiApiKey}
                onChange={(e) =>
                  setSettings({ ...settings, openaiApiKey: e.target.value })
                }
                placeholder="Cấu hình trong backend/.env"
                className="input pr-10"
                disabled
              />
              <button
                type="button"
                onClick={() => toggleShowKey('openai')}
                className="absolute right-3 top-1/2 -translate-y-1/2"
              >
                {showKeys.openai ? (
                  <EyeOff className="w-5 h-5 text-gray-400" />
                ) : (
                  <Eye className="w-5 h-5 text-gray-400" />
                )}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Google API Key (Gemini)
            </label>
            <div className="relative">
              <input
                type={showKeys.google ? 'text' : 'password'}
                value={settings.googleApiKey}
                onChange={(e) =>
                  setSettings({ ...settings, googleApiKey: e.target.value })
                }
                placeholder="Cấu hình trong backend/.env"
                className="input pr-10"
                disabled
              />
              <button
                type="button"
                onClick={() => toggleShowKey('google')}
                className="absolute right-3 top-1/2 -translate-y-1/2"
              >
                {showKeys.google ? (
                  <EyeOff className="w-5 h-5 text-gray-400" />
                ) : (
                  <Eye className="w-5 h-5 text-gray-400" />
                )}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Anthropic API Key (Claude)
            </label>
            <div className="relative">
              <input
                type={showKeys.anthropic ? 'text' : 'password'}
                value={settings.anthropicApiKey}
                onChange={(e) =>
                  setSettings({ ...settings, anthropicApiKey: e.target.value })
                }
                placeholder="Cấu hình trong backend/.env"
                className="input pr-10"
                disabled
              />
              <button
                type="button"
                onClick={() => toggleShowKey('anthropic')}
                className="absolute right-3 top-1/2 -translate-y-1/2"
              >
                {showKeys.anthropic ? (
                  <EyeOff className="w-5 h-5 text-gray-400" />
                ) : (
                  <Eye className="w-5 h-5 text-gray-400" />
                )}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Ollama Base URL
            </label>
            <input
              type="text"
              value={settings.ollamaBaseUrl}
              onChange={(e) =>
                setSettings({ ...settings, ollamaBaseUrl: e.target.value })
              }
              placeholder="http://localhost:11434"
              className="input"
              disabled
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Default Provider
              </label>
              <select
                value={settings.defaultProvider}
                onChange={(e) =>
                  setSettings({ ...settings, defaultProvider: e.target.value })
                }
                className="input"
              >
                <option value="openai">OpenAI</option>
                <option value="gemini">Gemini</option>
                <option value="claude">Claude</option>
                <option value="ollama">Ollama</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Default Model
              </label>
              <select
                value={settings.defaultModel}
                onChange={(e) =>
                  setSettings({ ...settings, defaultModel: e.target.value })
                }
                className="input"
              >
                {getProviderModels(settings.defaultProvider).length > 0 ? (
                  getProviderModels(settings.defaultProvider).map((model) => (
                    <option key={model} value={model}>
                      {model}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="gpt-4o-mini">gpt-4o-mini</option>
                    <option value="gpt-4o">gpt-4o</option>
                    <option value="gemini-1.5-flash">gemini-1.5-flash</option>
                    <option value="claude-3-5-haiku-latest">claude-3-5-haiku-latest</option>
                  </>
                )}
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Chunking Settings */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Chunking
        </h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Default Strategy
            </label>
            <select
              value={settings.defaultChunkingStrategy}
              onChange={(e) =>
                setSettings({ ...settings, defaultChunkingStrategy: e.target.value })
              }
              className="input"
            >
              <option value="hybrid">Hybrid (Cấu trúc + Ngữ nghĩa)</option>
              <option value="semantic">Semantic (Dựa trên embedding)</option>
              <option value="agentic">Agentic (LLM-powered)</option>
              <option value="recursive">Recursive (Phân cấp nhanh)</option>
            </select>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Chunk Size Min
              </label>
              <input
                type="number"
                value={settings.chunkSizeMin}
                onChange={(e) =>
                  setSettings({ ...settings, chunkSizeMin: parseInt(e.target.value) })
                }
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Chunk Size Max
              </label>
              <input
                type="number"
                value={settings.chunkSizeMax}
                onChange={(e) =>
                  setSettings({ ...settings, chunkSizeMax: parseInt(e.target.value) })
                }
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Overlap
              </label>
              <input
                type="number"
                value={settings.chunkOverlap}
                onChange={(e) =>
                  setSettings({ ...settings, chunkOverlap: parseInt(e.target.value) })
                }
                className="input"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Cleanup Settings */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
          Dọn dẹp phiên bản cũ
        </h2>
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="cleanupEnabled"
              checked={settings.cleanupEnabled}
              onChange={(e) =>
                setSettings({ ...settings, cleanupEnabled: e.target.checked })
              }
              className="w-4 h-4 rounded border-gray-300"
            />
            <label
              htmlFor="cleanupEnabled"
              className="text-sm text-gray-700 dark:text-gray-300"
            >
              Tự động xóa chunk versions cũ
            </label>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
              Xóa sau (ngày)
            </label>
            <input
              type="number"
              value={settings.cleanupDays}
              onChange={(e) =>
                setSettings({ ...settings, cleanupDays: parseInt(e.target.value) })
              }
              className="input w-32"
              disabled={!settings.cleanupEnabled}
            />
          </div>
        </div>
      </div>

      <button
        onClick={handleSave}
        disabled={saving}
        className="btn btn-primary w-full flex items-center justify-center gap-2"
      >
        {saving ? (
          <Loader2 className="w-5 h-5 animate-spin" />
        ) : (
          <Save className="w-5 h-5" />
        )}
        Lưu cài đặt
      </button>
    </div>
  )
}
