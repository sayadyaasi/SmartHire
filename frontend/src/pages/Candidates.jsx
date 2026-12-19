import { useEffect, useMemo, useState } from 'react'
import { Download, Filter, Search, SlidersHorizontal, UserRound } from 'lucide-react'
import api from '../services/api.js'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

function Match({ analysis }) {
  if (!analysis) return <span className="muted">Not analyzed</span>
  const color = analysis.score >= 75 ? 'score-high' : analysis.score >= 45 ? 'score-mid' : 'score-low'
  return <div className={`match-value ${color}`}><strong>{analysis.score}%</strong><span>match</span></div>
}

export default function Candidates({ mode = 'applications' }) {
  const [jobs, setJobs] = useState([])
  const [candidates, setCandidates] = useState([])
  const [filters, setFilters] = useState({ q: '', job_id: '', status: '', skill: '', min_score: '', sort: 'score' })
  const [notice, setNotice] = useState(null)

  useEffect(() => {
    api.get('/jobs').then(({ data }) => setJobs(data)).catch((error) => setNotice({ type: 'error', message: error.userMessage }))
  }, [])

  async function loadCandidates(next = filters) {
    try {
      const params = Object.fromEntries(Object.entries(next).filter(([, value]) => value !== ''))
      const { data } = await api.get('/applications', { params })
      setCandidates(data)
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  useEffect(() => { loadCandidates(filters) }, [filters])

  async function updateStatus(candidate, status) {
    try {
      await api.patch(`/applications/${candidate.application_id}/status`, { status })
      setNotice({ type: 'success', message: `${candidate.name} marked ${status}.` })
      await loadCandidates()
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  async function downloadResume(resumeId, filename) {
    try {
      const { data } = await api.get(`/resumes/${resumeId}/download`, { responseType: 'blob' })
      const url = URL.createObjectURL(data)
      const link = document.createElement('a')
      link.href = url
      link.download = filename || 'resume.pdf'
      link.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  const selectedJob = useMemo(() => jobs.find((job) => String(job.id) === filters.job_id), [jobs, filters.job_id])

  return (
    <>
      <PageHeader eyebrow={mode === 'rankings' ? 'AI-ASSISTED REVIEW' : 'TALENT PIPELINE'} title={mode === 'rankings' ? 'Candidate rankings' : 'Applications'} description={mode === 'rankings' ? 'Compare candidates by actual resume-to-role match scores and skills.' : 'Review applications submitted by candidates and update hiring statuses.'} />
      <Notice notice={notice} onClose={() => setNotice(null)} />
      <section className="panel candidate-panel">
        <div className="candidate-toolbar">
          <div className="candidate-toolbar-title"><div><h2>{mode === 'rankings' ? 'Candidate rankings' : 'Submitted applications'}</h2><p>{candidates.length} results in your workspace</p></div></div>
          <div className="filter-row">
            <label className="search-input"><Search size={16} /><input value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} placeholder="Search name or email" /></label>
            <select aria-label="Filter by job" value={filters.job_id} onChange={(e) => setFilters({ ...filters, job_id: e.target.value })}><option value="">All jobs</option>{jobs.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}</select>
            <select aria-label="Filter by status" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}><option value="">All statuses</option><option value="review">Review</option><option value="shortlisted">Shortlisted</option><option value="rejected">Rejected</option><option value="hired">Hired</option></select>
            <label className="compact-filter"><SlidersHorizontal size={15} /><input type="number" min="0" max="100" placeholder="Min score" value={filters.min_score} onChange={(e) => setFilters({ ...filters, min_score: e.target.value })} /></label>
          </div>
        </div>
        <div className="filter-secondary"><span><Filter size={14} /> Refine results</span><input className="skill-filter" value={filters.skill} onChange={(e) => setFilters({ ...filters, skill: e.target.value })} placeholder="Filter by skill (e.g. Python)" />        <select value={filters.sort} aria-label="Sort candidates" onChange={(e) => setFilters({ ...filters, sort: e.target.value })}><option value="score">Highest match first</option><option value="name">Name</option><option value="newest">Newest</option></select></div>
        {selectedJob && <div className="job-filter-note">Showing applicants for <strong>{selectedJob.title}</strong></div>}
        <div className="table-scroll"><table className="data-table"><thead><tr><th>Candidate</th><th>Role</th><th>Match</th><th>Top skills</th><th>Application</th><th>AI signal details</th><th>Resume</th></tr></thead>
          <tbody>{candidates.map((candidate) => <tr key={candidate.id}>
            <td><div className="candidate-cell"><div className="candidate-avatar"><UserRound size={17} /></div><div><strong>{candidate.name}</strong><span>{candidate.email || 'Email not extracted'}</span></div></div></td>
            <td>{candidate.job_title}</td>
            <td><Match analysis={candidate.analysis} /></td>
            <td><div className="table-skills">{candidate.skills.slice(0, 3).map((skill) => <span className="skill-chip" key={skill}>{skill}</span>)}{candidate.skills.length > 3 && <span className="more-chip">+{candidate.skills.length - 3}</span>}</div></td>
            <td><select className={`status-select status-${candidate.status}`} value={candidate.status} onChange={(e) => updateStatus(candidate, e.target.value)}><option value="review">Review</option><option value="shortlisted">Shortlisted</option><option value="rejected">Rejected</option><option value="hired">Hired</option></select></td>
            <td><div className="skill-explanation"><span className="matched-line">Matched: {candidate.analysis?.matched_skills?.join(', ') || '—'}</span><span className="missing-line">Missing: {candidate.analysis?.missing_skills?.join(', ') || '—'}</span></div></td>
            <td><div className="resume-downloads">{(candidate.resumes || []).map((resume) => <button className="download-button" key={resume.id} onClick={() => downloadResume(resume.id, resume.filename)} title={resume.filename}><Download size={14} /> PDF</button>)}</div>{!candidate.resumes?.length && <span className="muted">No file</span>}</td>
          </tr>)}</tbody>
        </table></div>
        {!candidates.length && <div className="empty-state"><div className="empty-illustration"><UserRound size={25} /></div><h2>No candidates match yet</h2><p>{filters.q || filters.skill || filters.status || filters.min_score ? 'Try adjusting your filters.' : 'Upload a resume to a job opening to begin your review.'}</p></div>}
      </section>
      <p className="ai-disclaimer">AI match scores summarize resume-to-role similarity and skill coverage. They are advisory only and do not make or replace hiring decisions.</p>
    </>
  )
}
