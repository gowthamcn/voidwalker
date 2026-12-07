import React, { useState, useEffect } from 'react'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8002'

function App() {
  const [backend, setBackend] = useState('Checking')
  const [task, setTask] = useState('')
  const [tasks, setTasks] = useState([])
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    async function checkBackend() {
      try {
        const res = await fetch(`${API_BASE}/api/v1/health`, { credentials: 'include' })
        if (res.ok) {
          const data = await res.json()
          setBackend(data.status || 'Connected')
        } else {
          setBackend('Disconnected')
        }
      } catch {
        setBackend('Disconnected')
      }
    }
    checkBackend()
  }, [API_BASE])

  useEffect(() => {
    const stored = localStorage.getItem('voidwalker_tasks')
    if (stored) setTasks(JSON.parse(stored))
  }, [])

  useEffect(() => {
    localStorage.setItem('voidwalker_tasks', JSON.stringify(tasks))
  }, [tasks])

  async function handleCreateTask(e) {
    e.preventDefault()
    if (!task.trim()) return
    setCreating(true)
    try {
      const res = await fetch(`${API_BASE}/api/v1/tasks?project_id=Student_Attendance_System&original_task=${encodeURIComponent(task.trim())}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ goal: task.trim(), user_id: 'current_user' }),
      })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Task submission failed')
      }
      const data = await res.json()
      setTasks(function(p) {
        const newTask = { id: data.task_id || Date.now(), title: data.original_task || task.trim(), status: data.status || 'pending', project_id: data.project_id || 'Student_Attendance_System' }
        return [ ...p, newTask ]
      })
      setTask('')
    } catch (e) {
      console.error(e)
    } finally {
      setCreating(false)
    }
  }

  useEffect(() => {
    let mounted = true
    if (tasks.length > 0 && backend === 'Connected') {
      const lastTask = tasks[tasks.length - 1]
      const eventSource = new EventSource(`${API_BASE}/api/v1/sse/${lastTask.id}?token=${Math.random()}`)
      eventSource.onmessage = function(e) { if (!mounted) return; setTasks(function(p) { return p.map(function(tt) { return tt.id === lastTask.id ? { ...tt, status: e.data || tt.status } : tt }) })
      }
      eventSource.onerror = function() {}
      return function() { mounted = false; eventSource.close() }
    }
  }, [tasks, backend, API_BASE])

  var taskDom = null
  if (tasks.length > 0) {
    taskDom = tasks.slice().reverse().slice(0, 4).map(function(t) {
      return React.createElement('div', { key: t.id, className: 'flex items-center gap-2 py-2 border-b border-white/10' },
        React.createElement('span', { className: 'status-dot text-violet-300 small' }),
        React.createElement('span', { className: 'text-white small' }, t.title),
        React.createElement('span', { className: 'text-white/40 small' }, t.status)
      )
    })
  }

  return React.createElement('div', { className: 'min-h-screen bg-navy text-white p-6' },
    React.createElement('header', { className: 'border-b border-white/20 pb-4 mb-6' },
      React.createElement('h1', { className: 'text-2xl font-bold' }, 'VOIDWALKER'),
      React.createElement('p', { className: 'text-sm text-white/60' }, 'Think. Plan. Collaborate. Execute. Evolve.')
    ),
    React.createElement('div', { className: 'mb-4' },
      React.createElement('div', { className: 'inline-flex items-center gap-2 px-3 py-1 rounded-md border border-white/20 bg-navy/50' },
        React.createElement('span', { className: 'text-white/60 text-sm font-medium' }, 'Backend'),
        React.createElement('span', { className: `status-dot ${backend === 'Connected' ? 'online' : ''}` }),
        React.createElement('span', { className: 'text-white/60 text-sm' }, backend)
      )
    ),
    React.createElement('nav', { className: 'mb-4' },
      React.createElement('button', { className: 'mr-4 hover:text-violet-300 transition-colors' }, 'Overview'),
      React.createElement('button', { className: 'mr-4 hover:text-violet-300 transition-colors' }, 'Tasks'),
      React.createElement('button', { className: 'mr-4 hover:text-violet-300 transition-colors' }, 'Agents'),
      React.createElement('button', { className: 'mr-4 hover:text-violet-300 transition-colors' }, 'Timeline')
    ),
    React.createElement('main', { className: 'grid grid-cols-1 lg:grid-cols-3 gap-4' },
      React.createElement('div', { className: 'bg-white/5 rounded-lg p-4 mb-4' },
        React.createElement('h3', { className: 'font-semibold mb-2' }, 'Task Overview'),
        React.createElement('p', { className: 'text-white/60 small' }, 'No tasks yet.'),
        tasks.length > 0 && tasks.map(function(t) {
          return React.createElement('div', { key: t.id, className: 'mt-2 p-2 bg-white/10 rounded' },
            React.createElement('strong', null, t.title), ' - ',
            React.createElement('span', { className: 'text-violet-300 small' }, t.status)
          )
        }),
      ),
      React.createElement('div', { className: 'grid grid-cols-2 gap-2 mb-4' },
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Planner'), React.createElement('p', { className: 'text-white/60 small' }, 'Strategy')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Researcher'), React.createElement('p', { className: 'text-white/60 small' }, 'Information')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Architect'), React.createElement('p', { className: 'text-white/60 small' }, 'Design')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Developer'), React.createElement('p', { className: 'text-white/60 small' }, 'Implementation')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Tester'), React.createElement('p', { className: 'text-white/60 small' }, 'QA')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Debugger'), React.createElement('p', { className: 'text-white/60 small' }, 'Issues')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Reviewer'), React.createElement('p', { className: 'text-white/60 small' }, 'Review')),
        React.createElement('div', { className: 'bg-white/5 rounded-lg p-2' }, React.createElement('h4', null, 'Memory'), React.createElement('p', { className: 'text-white/60 small' }, 'Knowledge'))
      ),
      taskDom
    ),
    React.createElement('div', { className: 'mt-8' },
      React.createElement('h3', { className: 'font-semibold mb-2' }, 'Create a Task'),
      React.createElement('form', { onSubmit: handleCreateTask, className: 'space-y-3' },
        React.createElement('div', null,
          React.createElement('textarea', {
            value: task,
            onChange: function(e) { setTask(e.target.value) },
            placeholder: 'Describe what you want VOIDWALKER to accomplish...',
            rows: 3,
            className: 'resize-w bg-navy/5 border border-white/30 rounded px-3 py-2 text-white focus:bg-navy/20 focus:outline-none',
            disabled: creating,
            required: true
          }),
          React.createElement('button', {
            type: 'submit',
            className: 'primary-button bg-violet-600 hover:bg-violet-500 text-white font-medium rounded px-4 py-2 transition-colors disabled:opacity-50 ' + (creating ? 'animate-pulse' : ''),
            disabled: creating
          },
          creating ? 'Creating...' : 'Create Task ‒')
        )
      )
    )
  )
}

export default App

