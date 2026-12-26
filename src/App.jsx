import { useState } from 'react'

async function askAgent(message, history, onEvent) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  })

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error ?? 'The server did not answer. Is it running?')
  }
  if (!response.body) {
    throw new Error('The server did not return a response stream.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    buffer += decoder.decode(value, { stream: !done })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''

    for (const line of lines) {
      if (line) onEvent(JSON.parse(line))
    }

    if (done) break
  }

  if (buffer.trim()) onEvent(JSON.parse(buffer))
}

export default function App() {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [waiting, setWaiting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const message = draft.trim()
    if (!message || waiting) return

    const history = []
    for (const entry of messages) {
      if (entry.role === 'user') {
        history.push({ role: 'user', text: entry.text })
      } else if (entry.role === 'agent') {
        if (entry.text) {
          history.push({ role: 'agent', text: entry.text })
        } else if (history.at(-1)?.role === 'user') {
          // Drop failed turns that produced no reply so the next turn doesn't retry them.
          history.pop()
        }
      }
    }

    const replyId = crypto.randomUUID()
    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: 'user', text: message },
      { id: replyId, role: 'agent', text: '' },
    ])
    setDraft('')
    setWaiting(true)

    try {
      await askAgent(message, history, (item) => {
        if (item.type === 'token') {
          setMessages((current) =>
            current.map((entry) =>
              entry.id === replyId
                ? { ...entry, text: entry.text + item.text }
                : entry,
            ),
          )
        } else if (item.type === 'tool_start') {
          setMessages((current) => [
            ...current,
            {
              id: crypto.randomUUID(),
              role: 'tool',
              name: item.name,
              args: item.args,
              status: 'running',
            },
          ])
        } else if (item.type === 'tool_end') {
          setMessages((current) => {
            const index = current.findLastIndex(
              (entry) =>
                entry.role === 'tool' &&
                entry.name === item.name &&
                entry.status === 'running',
            )
            if (index < 0) return current
            return current.map((entry, entryIndex) =>
              entryIndex === index
                ? { ...entry, result: item.result, status: 'done' }
                : entry,
            )
          })
        } else if (item.type === 'error') {
          setMessages((current) => [
            ...current,
            { id: crypto.randomUUID(), role: 'error', text: item.error },
          ])
        }
      })
    } catch (error) {
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: 'error', text: error.message },
      ])
    } finally {
      setWaiting(false)
    }
  }

  return (
    <main>
      <h1>AI agent</h1>

      <div className="messages" aria-live="polite">
        {messages.length === 0 && (
          <p className="hint">Send a message to start.</p>
        )}
        {messages.map((message) =>
          message.role === 'tool' ? (
            <div key={message.id} className={`message tool ${message.status}`}>
              <strong>
                {message.status === 'running' ? 'Using' : 'Used'} {message.name}
              </strong>
              <code>{JSON.stringify(message.args)}</code>
              {message.result && <span>{message.result}</span>}
            </div>
          ) : (
            <p key={message.id} className={`message ${message.role}`}>
              {message.text}
            </p>
          ),
        )}
        {waiting && <p className="hint">Working…</p>}
      </div>

      <form onSubmit={handleSubmit}>
        <input
          aria-label="Your message"
          placeholder="Type a message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          autoFocus
        />
        <button disabled={waiting}>Send</button>
      </form>
    </main>
  )
}
