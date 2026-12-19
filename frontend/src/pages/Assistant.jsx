import { useState } from 'react'
import { Bot, Send, Sparkles } from 'lucide-react'
import api from '../services/api.js'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

const suggestions = [
  'How many resumes have been uploaded?',
  'Who has the highest match score for this job?',
  'Which candidates have Python skills?',
  'Show candidates with scores above 75%.',
  'Which candidates are missing AWS skills?',
  'How many candidates have been shortlisted?',
]

export default function Assistant() {
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState([])
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState(null)

  async function send(text = question) {
    const prompt = text.trim()
    if (!prompt || busy) return
    setMessages((items) => [...items, { role: 'user', text: prompt }])
    setQuestion('')
    setBusy(true)
    setNotice(null)
    try {
      const { data } = await api.post('/chat', { question: prompt })
      setMessages((items) => [...items, { role: 'assistant', text: data.answer }])
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader eyebrow="RECRUITER TOOLS" title="Ask your talent assistant." description="Get answers grounded in candidate and application records in your workspace." />
      <Notice notice={notice} onClose={() => setNotice(null)} />
      <div className="assistant-layout">
        <section className="assistant-chat panel">
          <div className="assistant-top"><div className="assistant-avatar"><Bot size={19} /></div><div><strong>ResumeAI assistant</strong><span><i className="status-dot" /> Connected to your workspace data</span></div><span className="panel-tag">PRIVATE</span></div>
          <div className="message-list">
            <div className="chat-message assistant-message"><div className="message-avatar"><Sparkles size={15} /></div><div><strong>Assistant</strong><p>Hi! I can answer questions about your resumes, candidates, skills, match scores, and application statuses. My answers are based on your saved records.</p></div></div>
            {messages.map((message, index) => <div className={`chat-message ${message.role === 'user' ? 'user-message' : 'assistant-message'}`} key={index}><div className="message-avatar">{message.role === 'user' ? 'You' : <Sparkles size={15} />}</div><div><strong>{message.role === 'user' ? 'You' : 'Assistant'}</strong><p>{message.text}</p></div></div>)}
            {busy && <div className="assistant-thinking">Checking your workspace records…</div>}
          </div>
          {!messages.length && <div className="suggestion-area"><span>TRY ASKING</span><div>{suggestions.map((item) => <button key={item} onClick={() => send(item)}>{item}</button>)}</div></div>}
          <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); send() }}>
            <input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a question about your candidates…" maxLength={1000} />
            <button className="button button-primary" disabled={!question.trim() || busy} aria-label="Send question"><Send size={17} /></button>
          </form>
          <p className="chat-footnote">Answers use only your recruiter account’s database records. Unsupported questions are not guessed.</p>
        </section>
        <aside className="assistant-aside">
          <div className="panel assistant-info"><div className="assistant-info-icon"><Sparkles size={20} /></div><h2>Evidence, not guesswork.</h2><p>The assistant runs simple, database-backed queries over your own recruitment workspace.</p><ul><li>Only your jobs and candidates</li><li>No external AI service calls</li><li>Doesn’t invent candidates or scores</li></ul></div>
          <div className="panel assistant-safety"><strong>AI is decision support</strong><p>Use match signals as one part of a fair, human-led review. The assistant does not recommend automatic rejection.</p></div>
        </aside>
      </div>
    </>
  )
}
