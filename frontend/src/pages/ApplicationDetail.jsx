import { useEffect, useState } from 'react'
import { ArrowLeft, BriefcaseBusiness, CheckCircle2, Clock3, Download, FileText } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import api from '../services/api.js'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

export default function ApplicationDetail() {
  const { applicationId } = useParams()
  const [application, setApplication] = useState(null)
  const [notice, setNotice] = useState(null)

  useEffect(() => {
    api.get(`/applications/${applicationId}`)
      .then(({ data }) => setApplication(data))
      .catch((error) => setNotice({ type: 'error', message: error.userMessage }))
  }, [applicationId])

  async function downloadResume() {
    try {
      const { data } = await api.get(`/resumes/${application.resume_id}/download`, { responseType: 'blob' })
      const url = URL.createObjectURL(data)
      const link = document.createElement('a')
      link.href = url
      link.download = application.resume_filename || 'resume.pdf'
      link.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      setNotice({ type: 'error', message: error.userMessage })
    }
  }

  return <>
    <PageHeader eyebrow="APPLICATION DETAILS" title={application?.job_title || 'Application'} description="Your submitted details, processing status, and available analysis." action={<Link className="button button-quiet" to="/candidate/applications"><ArrowLeft size={15} /> My applications</Link>} />
    <Notice notice={notice} />
    {!application && !notice && <div className="loading-panel">Loading application…</div>}
    {application && <div className="application-detail-grid">
      <section className="panel application-detail-card">
        <div className="detail-heading"><span className="application-job-icon"><BriefcaseBusiness size={19} /></span><span className={`status-pill status-${application.status}`}>{application.status}</span></div>
        <h2>{application.job_title}</h2>
        <div className="application-date"><Clock3 size={14} /> Submitted {new Date(application.submitted_at).toLocaleString()}</div>
        <div className="processing-line"><CheckCircle2 size={15} /> Resume {application.processing_status}</div>
        <div className="detail-section"><h3>Resume</h3><div className="resume-detail-row"><FileText size={17} /><span>{application.resume_filename || 'No resume attached'}</span>{application.resume_id && <button className="download-button" onClick={downloadResume}><Download size={14} /> Download</button>}</div></div>
        {application.analysis && <div className="detail-section"><h3>Resume analysis</h3><div className="candidate-score-card"><span>AI match signal</span><strong>{application.analysis.score}%</strong><small>TF-IDF similarity: {application.analysis.similarity_score}% · Required-skill coverage: {application.analysis.skill_coverage}%</small></div>
          <div className="detail-skills"><div><strong className="matched-line">Matched skills</strong><div className="skill-list">{application.analysis.matched_skills.length ? application.analysis.matched_skills.map((skill) => <span className="skill-chip" key={skill}>{skill}</span>) : <span className="muted">No matched skills were identified.</span>}</div></div>
          <div><strong className="missing-line">Skills to develop</strong><div className="skill-list">{application.analysis.missing_skills.length ? application.analysis.missing_skills.map((skill) => <span className="skill-chip missing-chip" key={skill}>{skill}</span>) : <span className="muted">No required skills are missing.</span>}</div></div></div>
        </div>}
        <p className="ai-disclaimer">AI match scores summarize resume and job content. Recruiters make their own hiring decisions.</p>
      </section>
      <aside className="panel application-job-detail"><div className="section-title-row"><div><h2>Application status</h2><p>Latest update from the hiring team</p></div></div><span className={`status-pill status-${application.status}`}>{application.status}</span><div className="privacy-card"><CheckCircle2 size={17} /><div><strong>Your application is private</strong><span>Only you and the recruiter responsible for this job can view these details.</span></div></div></aside>
    </div>}
  </>
}
