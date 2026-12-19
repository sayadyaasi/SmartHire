import { useEffect, useState } from 'react'
import { BriefcaseBusiness, Check, Edit3, Plus, ToggleLeft, ToggleRight, X } from 'lucide-react'
import api from '../services/api.js'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

const emptyForm = { title: '', description: '', required_skills: '', qualifications: '', experience: '' }

export default function Jobs() {
  const [jobs, setJobs] = useState([])
  const [form, setForm] = useState(emptyForm)
  const [editing, setEditing] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)

  async function loadJobs() {
    try {
      const { data } = await api.get('/jobs')
      setJobs(data)
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  useEffect(() => { loadJobs() }, [])

  function startCreate() {
    setEditing(null)
    setForm(emptyForm)
    setShowForm(true)
  }

  function startEdit(job) {
    setEditing(job.id)
    setForm({
      title: job.title,
      description: job.description,
      required_skills: job.required_skills.join(', '),
      qualifications: job.qualifications,
      experience: job.experience,
    })
    setShowForm(true)
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setNotice(null)
    const payload = {
      ...form,
      required_skills: form.required_skills.split(',').map((skill) => skill.trim()).filter(Boolean),
    }
    try {
      if (editing) await api.put(`/jobs/${editing}`, payload)
      else await api.post('/jobs', payload)
      setNotice({ type: 'success', message: editing ? 'Job opening updated.' : 'Job opening created.' })
      setShowForm(false)
      await loadJobs()
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    } finally {
      setBusy(false)
    }
  }

  async function toggle(job) {
    try {
      await api.patch(`/jobs/${job.id}/status`, { is_open: !job.is_open })
      await loadJobs()
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="RECRUITMENT"
        title="Job openings"
        description="Create clear role profiles and manage which openings candidates can see."
        action={<button className="button button-primary" onClick={startCreate}><Plus size={17} /> New opening</button>}
      />
      <Notice notice={notice} onClose={() => setNotice(null)} />
      {showForm && <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false) }}>
        <section className="modal-card">
          <div className="modal-heading"><div><div className="eyebrow">{editing ? 'EDIT ROLE' : 'NEW ROLE'}</div><h2>{editing ? 'Update job opening' : 'Create a job opening'}</h2></div><button className="icon-button" onClick={() => setShowForm(false)} aria-label="Close"><X size={20} /></button></div>
          <form onSubmit={submit} className="form-stack">
            <label>Job title<input required minLength="2" maxLength="180" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Senior Python Engineer" /></label>
            <label>Job description<textarea required minLength="20" maxLength="20000" rows="5" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Describe the role, responsibilities, and what success looks like…" /></label>
            <label>Required skills <span className="label-hint">Separate each skill with a comma</span><input value={form.required_skills} onChange={(e) => setForm({ ...form, required_skills: e.target.value })} placeholder="Python, SQL, AWS, communication" /></label>
            <div className="form-row">
              <label>Experience<input maxLength="180" value={form.experience} onChange={(e) => setForm({ ...form, experience: e.target.value })} placeholder="e.g. 3+ years" /></label>
              <label>Qualifications<input maxLength="10000" value={form.qualifications} onChange={(e) => setForm({ ...form, qualifications: e.target.value })} placeholder="Degree or equivalent experience" /></label>
            </div>
            <div className="modal-actions"><button type="button" className="button button-quiet" onClick={() => setShowForm(false)}>Cancel</button><button className="button button-primary" disabled={busy}>{busy ? 'Saving…' : <><Check size={16} /> {editing ? 'Save changes' : 'Create opening'}</>}</button></div>
          </form>
        </section>
      </div>}
      <div className="job-summary-row">
        <div className="job-summary"><span className="summary-icon"><BriefcaseBusiness size={19} /></span><span><strong>{jobs.length}</strong><small>Total openings</small></span></div>
        <div className="job-summary"><span className="summary-icon summary-icon-green"><ToggleRight size={20} /></span><span><strong>{jobs.filter((job) => job.is_open).length}</strong><small>Currently open</small></span></div>
      </div>
      <div className="job-grid">
        {jobs.map((job) => <article className="job-card" key={job.id}>
          <div className="job-card-top"><div className="job-icon"><BriefcaseBusiness size={20} /></div><span className={`status-pill ${job.is_open ? 'status-open' : 'status-closed'}`}>{job.is_open ? 'Open' : 'Closed'}</span></div>
          <h2>{job.title}</h2><p className="job-description">{job.description}</p>
          {job.required_skills.length > 0 && <div className="skill-list">{job.required_skills.map((skill) => <span className="skill-chip" key={skill}>{skill}</span>)}</div>}
          <div className="job-card-meta">{job.experience && <span>{job.experience}</span>}<span>Created {new Date(job.created_at).toLocaleDateString()}</span></div>
          <div className="job-card-actions">
            <button className="text-button" onClick={() => startEdit(job)}><Edit3 size={15} /> Edit</button>
            <button className="text-button" onClick={() => toggle(job)}>{job.is_open ? <ToggleLeft size={17} /> : <ToggleRight size={17} />}{job.is_open ? 'Close role' : 'Reopen'}</button>
          </div>
        </article>)}
      </div>
      {!jobs.length && <div className="empty-panel"><div className="empty-illustration"><BriefcaseBusiness size={25} /></div><h2>Start with your first job opening</h2><p>Add the role details and required skills. Candidates can then browse and apply.</p><button className="button button-primary" onClick={startCreate}><Plus size={17} /> Create job opening</button></div>}
    </>
  )
}
