import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import HomePage from './pages/HomePage'
import UploadPage from './pages/UploadPage'
import LibraryPage from './pages/LibraryPage'
import SearchPage from './pages/SearchPage'
import ChatPage from './pages/ChatPage'
import SettingsPage from './pages/SettingsPage'
import BookDetailPage from './pages/BookDetailPage'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="library" element={<LibraryPage />} />
        <Route path="library/book/:bookId" element={<BookDetailPage />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="chat" element={<ChatPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  )
}

export default App
