import { useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, BriefcaseBusiness, CheckCircle2, Clock3, FileText, MapPin, Upload, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import api from '../services/api.js'
import { useAuth } from '../context/AuthContext.jsx'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

const viewTitles = {
  dashboard: ['CANDIDATE DASHBOARD', 'Your next opportunity starts here.'],
  jobs: ['EXPLORE OPPORTUNITIES', 'Browse jobs'],
  applications: ['APPLICATION TRACKER', 'My applications'],
  resumes: ['YOUR DOCUMENTS', 'My resumes'],
}

export default function CandidatePortal({ view = 'dashboard' }) {
  const { user } = useAuth()
  const [jobs, setJobs] = useState([])
  const [applications, setApplications] = useState([])
  const [resumes, setResumes] = useState([])
  const [notice, setNotice] = useState(null)
  const [busyJob, setBusyJob] = useState(null)

  async function refresh() {
    try {
      const requests = [api.get('/jobs'), api.get('/applications')]
      if (view === 'resumes') requests.push(api.get('/resumes/my-files'))
      const results = await Promise.all(requests)
      setJobs(results[0].data)
      setApplications(results[1].data)
      if (view === 'resumes') setResumes(results[2].data)
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  useEffect(() => { refresh() }, [view])

  async function submitApplication(jobId, event) {
    const file = event.target.files?.[0]
    if (!file) return
    setBusyJob(jobId)
    setNotice(null)
    const body = new FormData()
    body.append('file', file)
    try {
      await api.post(`/resumes/my-upload?job_id=${jobId}`, body)
      setNotice({ type: 'success', message: 'Your application and resume were submitted and analyzed.' })
      await refresh()
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    } finally {
      setBusyJob(null)
      event.target.value = ''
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

  const [eyebrow, title] = viewTitles[view]
  const description = view === 'dashboard'
    ? 'Explore available openings and follow your submitted applications.'
    : view === 'jobs'
      ? 'Review the complete role description and required skills before applying.'
      : view === 'applications'
        ? 'See each application, its processing status, and recruiter decision.'
        : 'Private copies of the resumes you submitted with your applications.'

  return (
    <>
      <PageHeader eyebrow={eyebrow} title={view === 'dashboard' ? `Welcome, ${user?.name?.split(' ')[0] || 'there'}.` : title} description={description} />
      <Notice notice={notice} onClose={() => setNotice(null)} />

      {view === 'dashboard' && <>
        <div className="metrics-grid candidate-metrics">
          <div className="metric-card"><div className="metric-icon blue"><BriefcaseBusiness size={19} /></div><span className="metric-label">Available jobs</span><strong className="metric-value">{jobs.length}</strong><Link className="metric-note metric-link" to="/candidate/jobs">Browse openings <ArrowUpRight size={13} /></Link></div>
          <div className="metric-card"><div className="metric-icon violet"><FileText size={19} /></div><span className="metric-label">My applications</span><strong className="metric-value">{applications.length}</strong><Link className="metric-note metric-link" to="/candidate/applications">Track applications <ArrowUpRight size={13} /></Link></div>
          <div className="metric-card"><div className="metric-icon green"><CheckCircle2 size={19} /></div><span className="metric-label">Processed</span><strong className="metric-value">{applications.filter((application) => application.processing_status === 'processed').length}</strong><span className="metric-note">Resume analysis complete</span></div>
          <div className="metric-card"><div className="metric-icon amber"><Clock3 size={19} /></div><span className="metric-label">In review</span><strong className="metric-value">{applications.filter((application) => application.status === 'review').length}</strong><span className="metric-note">Recruiter review status</span></div>
        </div>
        <div className="dashboard-panels candidate-dashboard-panels">
          <section className="panel recent-panel"><div className="panel-heading"><div><h2>Recent applications</h2><p>Status updates for the roles you applied to</p></div><Link className="text-button" to="/candidate/applications">View all <ArrowRight size={14} /></Link></div>
            {applications.length ? <div className="recent-list">{applications.slice(0, 5).map((application) => <Link className="recent-row candidate-recent-row" to={`/candidate/applications/${application.application_id}`} key={application.application_id}>
              <div className="file-icon"><BriefcaseBusiness size={17} /></div><div className="recent-main"><strong>{application.job_title}</strong><span>Applied {new Date(application.submitted_at).toLocaleDateString()}</span></div><span className={`status-pill status-${application.status}`}>{application.status}</span><ArrowUpRight size={15} />
            </Link>)}</div> : <div className="empty-state compact"><p>You have not applied to any openings yet.</p><Link className="button button-primary" to="/candidate/jobs">Explore jobs</Link></div>}
          </section>
          <section className="panel candidate-quick-panel"><div className="quick-profile-icon"><UserRound size={20} /></div><h2>Your candidate profile</h2><p>Applications are linked to your account. Only the recruiter responsible for each job can review them.</p><Link className="text-button" to="/candidate/profile">View profile <ArrowRight size={14} /></Link></section>
        </div>
      </>}

      {view === 'jobs' && <section className="candidate-jobs-section">
        <div className="section-title-row"><div><h2>Open opportunities</h2><p>{jobs.length} active roles</p></div><span className="portal-section-icon"><BriefcaseBusiness size={18} /></span></div>
        {jobs.length ? <div className="portal-job-list">{jobs.map((job) => {
          const existing = applications.find((application) => application.job_id === job.id)
          return <article className="portal-job-card" key={job.id}>
            <div className="portal-job-heading"><div><span className="eyebrow">OPEN POSITION</span><h3>{job.title}</h3></div><span className="job-card-symbol"><BriefcaseBusiness size={18} /></span></div>
            <p className="portal-job-description">{job.description}</p>
            {job.experience && <div className="portal-job-meta"><MapPin size={14} /> Experience: {job.experience}</div>}
            {job.required_skills.length > 0 && <div className="skill-list">{job.required_skills.map((skill) => <span className="skill-chip" key={skill}>{skill}</span>)}</div>}
            {job.qualifications && <div className="qualification-note"><strong>Qualifications</strong><span>{job.qualifications}</span></div>}
            <div className="portal-job-footer"><span>Posted {new Date(job.created_at).toLocaleDateString()}</span>
              {existing ? <Link className="button button-quiet" to={`/candidate/applications/${existing.application_id}`}>View application <ArrowUpRight size={15} /></Link> :
                <label className={`button button-primary upload-button ${busyJob === job.id ? 'disabled' : ''}`}><Upload size={15} /> {busyJob === job.id ? 'Applying…' : 'Apply with PDF'}<input type="file" accept="application/pdf,.pdf" disabled={busyJob === job.id} onChange={(event) => submitApplication(job.id, event)} /></label>}
            </div>
          </article>
        })}</div> : <div className="empty-panel"><h2>No open roles right now</h2><p>Check back later for new opportunities.</p></div>}
      </section>}

      {view === 'applications' && <section className="panel candidate-applications-panel">
        <div className="section-title-row"><div><h2>Submitted applications</h2><p>Your application details and current statuses</p></div><span className="portal-section-icon"><FileText size={18} /></span></div>
        {applications.length ? <div className="application-list">{applications.map((application) => <article className="application-card" key={application.application_id}>
          <div className="application-card-top"><span className="application-job-icon"><BriefcaseBusiness size={17} /></span><span className={`status-pill status-${application.status}`}>{application.status}</span></div>
          <h3>{application.job_title}</h3><div className="application-date"><Clock3 size={14} /> Applied {new Date(application.submitted_at).toLocaleDateString()}</div>
          <div className="processing-line"><CheckCircle2 size={15} /> Resume {application.processing_status}</div>
          {application.analysis && <div className="candidate-score-card"><span>AI match signal</span><strong>{application.analysis.score}%</strong><small>Matched {application.analysis.matched_skills.join(', ') || 'no required skills'}{application.analysis.missing_skills.length ? ` · Missing ${application.analysis.missing_skills.join(', ')}` : ''}</small></div>}
          <Link className="text-button application-download" to={`/candidate/applications/${application.application_id}`}>View application details <ArrowRight size={14} /></Link>
        </article>)}</div> : <div className="empty-state compact"><div className="empty-illustration"><FileText size={22} /></div><h3>No applications yet</h3><p>Browse an open role and apply with your PDF resume.</p><Link className="button button-primary" to="/candidate/jobs">Browse jobs</Link></div>}
      </section>}

      {view === 'resumes' && <section className="panel resume-history-panel">
        <div className="section-title-row"><div><h2>My submitted resumes</h2><p>Each PDF is linked to the job application where you submitted it.</p></div><span className="portal-section-icon"><FileText size={18} /></span></div>
        {resumes.length ? <div className="recent-list">{resumes.map((resume) => <div className="recent-row" key={resume.resume_id}>
          <div className="file-icon"><FileText size={17} /></div><div className="recent-main"><strong>{resume.filename}</strong><span>{resume.job_title} · Submitted {new Date(resume.uploaded_at).toLocaleDateString()}</span></div>
          {resume.analysis && <span className="resume-score">{resume.analysis.score}% match</span>}
          <button className="download-button" onClick={() => downloadResume(resume.resume_id, resume.filename)}>Download PDF</button>
        </div>)}</div> : <div className="empty-state compact"><div className="empty-illustration"><FileText size={22} /></div><h3>No resumes submitted</h3><p>Your resume will appear here after you apply to an opening.</p></div>}
      </section>}
      <p className="ai-disclaimer">AI match scores are informational summaries of resume and job content. Recruiters make their own decisions.</p>
    </>
  )
}
