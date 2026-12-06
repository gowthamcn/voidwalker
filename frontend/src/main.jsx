import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import './index.css'

const queryClient = new QueryClient()

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Router>
        <nav className="navbar bg-navy py-4 border-b border-white/20">
          <div className="max-w-7xl mx-auto px-6">
            <div className="flex items-center justify-between">
              <h1 className="text-xl font-bold">VOIDWALKER</h1>
              <div>
                <nav>
                  <a href="/" className="mr-4 text-white hover:text-violet-300">Overview</a>
                  <a href="/tasks" className="mr-4 text-white hover:text-violet-300">Tasks</a>
                  <a href="/agents" className="mr-4 text-white hover:text-violet-300">Agents</a>
                  <a href="/timeline" className="mr-4 text-white hover:text-violet-300">Timeline</a>
                </nav>
              </div>
            </div>
          </div>
        </nav>

        <div className="max-w-7xl mx-auto p-6">
          <Routes>
            <Route path="/" element={<div>Dashboard</div />} />
            <Route path="/tasks" element={<div>Task Planner</div />} />
            <Route path="/agents" element={<div>Agent Monitor</div />} />
            <Route path="/timeline" element={<div>Execution Timeline</div />} />
          </Routes>
        </div>
      </Router>
    </QueryClientProvider>
  )
}

ReactDOM.createRoot(
  document.getElementById('root') as HTMLElement
).render(<App />)
