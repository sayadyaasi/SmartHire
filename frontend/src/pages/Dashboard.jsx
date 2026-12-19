import { useEffect, useState } from 'react'
import { Activity, ArrowUpRight, BriefcaseBusiness, CheckCircle2, FileText, SearchCheck, Users, XCircle } from 'lucide-react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, BarChart, Bar, CartesianGrid, XAxis, YAxis } from 'recharts'
import api from '../services/api.js'
import PageHeader from '../components/PageHeader.jsx'
import Notice from '../components/Notice.jsx'

const colors = ['#dbeafe', '#6da4fa', '#1d4ed8', '#0f1f3a']

function MetricCard({ label, value, note, icon: Icon, tone }) {
  return (
    <div className="metric-card">
      <div className={`metric-icon ${tone}`}><Icon size={19} /></div>
      <span className="metric-label">{label}</span>
      <strong className="metric-value">{value}</strong>
      <span className="metric-note">{note}</span>
    </div>
  )
}

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get('/dashboard').then(({ data: result }) => setData(result)).catch((reason) => setError(reason.userMessage))
  }, [])

  return (
    <>
      <PageHeader eyebrow="RECRUITER OVERVIEW" title="Good hiring starts here." description="A clear view of your open roles, candidate pipeline, and recent activity." />
      {error && <Notice notice={{ type: 'error', message: error }} />}
      {!data && !error && <div className="loading-panel">Loading your workspace data…</div>}
      {data && <>
        <div className="metrics-grid">
          <MetricCard label="Total resumes" value={data.total_resumes} note="Across all job openings" icon={FileText} tone="blue" />
          <MetricCard label="Candidates" value={data.total_candidates} note="In your pipeline" icon={Users} tone="violet" />
          <MetricCard label="Open jobs" value={data.open_jobs} note={`${data.total_jobs} total openings`} icon={BriefcaseBusiness} tone="amber" />
          <MetricCard label="Avg. match score" value={`${data.average_match_score}%`} note="Based on analyzed resumes" icon={Activity} tone="green" />
        </div>
        <div className="metrics-grid secondary-metrics">
          <MetricCard label="Shortlisted" value={data.shortlisted_candidates} note="Your hiring decision" icon={CheckCircle2} tone="green" />
          <MetricCard label="Review needed" value={data.review_candidates} note="Awaiting your review" icon={SearchCheck} tone="blue" />
          <MetricCard label="Rejected" value={data.rejected_candidates} note="Your hiring decision" icon={XCircle} tone="rose" />
          <MetricCard label="Hired" value={data.hired_candidates} note="Marked as hired" icon={Users} tone="violet" />
        </div>
        <div className="dashboard-panels">
          <section className="panel chart-panel">
            <div className="panel-heading"><div><h2>Candidate pipeline</h2><p>Current application statuses</p></div><span className="panel-tag">LIVE DATA</span></div>
            <div className="chart-area">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart><Pie data={data.status_chart} dataKey="value" nameKey="name" innerRadius={66} outerRadius={92} paddingAngle={4} stroke="none">
                  {data.status_chart.map((entry, index) => <Cell key={entry.name} fill={colors[index % colors.length]} />)}
                </Pie><Tooltip /></PieChart>
              </ResponsiveContainer>
              <div className="chart-center"><strong>{data.total_candidates}</strong><span>candidates</span></div>
            </div>
            <div className="legend-list">{data.status_chart.map((entry, index) => <div key={entry.name}><span className="legend-dot" style={{ background: colors[index % colors.length] }} />{entry.name}<strong>{entry.value}</strong></div>)}</div>
          </section>
          <section className="panel chart-panel score-chart-panel">
            <div className="panel-heading"><div><h2>Match score distribution</h2><p>AI match signals, not hiring decisions</p></div><span className="subtle-icon"><ArrowUpRight size={17} /></span></div>
            <div className="bar-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.score_chart} margin={{ top: 10, right: 12, left: -22, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf1f7" />
                  <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: '#8b97a9', fontSize: 11 }} />
                  <YAxis allowDecimals={false} axisLine={false} tickLine={false} tick={{ fill: '#8b97a9', fontSize: 11 }} />
                  <Tooltip cursor={{ fill: '#f5f8fc' }} />
                  <Bar dataKey="value" name="Candidates" fill="#3977e5" radius={[7, 7, 0, 0]} maxBarSize={62} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="chart-footnote">Scores compare resume content with each job description and required skills.</div>
          </section>
        </div>
        <section className="panel recent-panel">
          <div className="panel-heading"><div><h2>Recent resume activity</h2><p>Latest uploads across your workspace</p></div><span className="panel-tag">RECENT</span></div>
          {data.recent_uploads.length ? <div className="recent-list">{data.recent_uploads.map((item, index) => (
            <div className="recent-row" key={`${item.filename}-${index}`}>
              <div className="file-icon"><FileText size={17} /></div>
              <div className="recent-main"><strong>{item.candidate_name}</strong><span>{item.filename}</span></div>
              <span className="recent-time">{new Date(item.uploaded_at).toLocaleString()}</span>
              <span className="status-pill status-processed">{item.status}</span>
            </div>
          ))}</div> : <div className="empty-state compact">No resume uploads yet. Add a job opening and review your first application.</div>}
        </section>
      </>}
    </>
  )
}
