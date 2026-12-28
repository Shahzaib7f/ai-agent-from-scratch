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

function ApprovalCard({ message, onDecide }) {
  const decided = message.decision !== null
  return (
    <div className={`message approval ${message.decision ?? 'pending'}`}>
      <strong>Allow {message.name}?</strong>
      <dl className="approval-args">
        {Object.entries(message.args).map(([key, value]) => (
          <div key={key}>
            <dt>{key}</dt>
            <dd>
              <pre>{typeof value === 'string' ? value : JSON.stringify(value, null, 2)}</pre>
            </dd>
          </div>
        ))}
      </dl>
      {decided ? (
        <span className="decision">
          {message.decision === 'allowed' ? 'Allowed' : 'Denied'}
        </span>
      ) : (
        <div className="approval-actions">
          <button
            type="button"
            className="allow"
            disabled={message.submitting}
            onClick={() => onDecide(message.approvalId, true)}
          >
            Allow
          </button>
          <button
            type="button"
            className="deny"
            disabled={message.submitting}
            onClick={() => onDecide(message.approvalId, false)}
          >
            Deny
          </button>
        </div>
      )}
    </div>
  )
}

export default function App() {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [waiting, setWaiting] = useState(false)

  async function sendApproval(approvalId, approved) {
    setMessages((current) =>
      current.map((entry) =>
        entry.role === 'approval' && entry.approvalId === approvalId
          ? { ...entry, submitting: true }
          : entry,
      ),
    )

    try {
      const response = await fetch(`/api/approvals/${approvalId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ approved }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        throw new Error(body.detail ?? 'Could not send your answer.')
      }
      setMessages((current) =>
        current.map((entry) =>
          entry.role === 'approval' && entry.approvalId === approvalId
            ? {
                ...entry,
                submitting: false,
                decision: approved ? 'allowed' : 'denied',
              }
            : entry,
        ),
      )
    } catch (error) {
      setMessages((current) => [
        ...current.map((entry) =>
          entry.role === 'approval' && entry.approvalId === approvalId
            ? { ...entry, submitting: false }
            : entry,
        ),
        { id: crypto.randomUUID(), role: 'error', text: error.message },
      ])
    }
  }

  function handleEvent(replyId, item) {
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
    } else if (item.type === 'approval') {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: 'approval',
          approvalId: item.id,
          name: item.name,
          args: item.args,
          decision: null,
          submitting: false,
        },
      ])
    } else if (item.type === 'error') {
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: 'error', text: item.error },
      ])
    }
  }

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
      await askAgent(message, history, (item) => handleEvent(replyId, item))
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
        {messages.map((message) => {
          if (message.role === 'tool') {
            return (
              <div key={message.id} className={`message tool ${message.status}`}>
                <strong>
                  {message.status === 'running' ? 'Using' : 'Used'} {message.name}
                </strong>
                <code>{JSON.stringify(message.args)}</code>
                {message.result && <span>{message.result}</span>}
              </div>
            )
          }
          if (message.role === 'approval') {
            return (
              <ApprovalCard
                key={message.id}
                message={message}
                onDecide={sendApproval}
              />
            )
          }
          return (
            <p key={message.id} className={`message ${message.role}`}>
              {message.text}
            </p>
          )
        })}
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
