export default function AnalysisDashboard({ analysis, onReset }) {
    const {
        company, year, sentiment, sentimentSummary,
        stats, overview, strengths, risks, redFlags,
        bsScore, bsLabel, sections, consistency,
    } = analysis;

    const sentimentIcon = { bullish: "📈", bearish: "📉", neutral: "➡️" }[sentiment];

    return (
        <div className="dashboard">

            {/* Header */}
            <div className="dash-header">
                <div className="dash-meta">
                    <div className="report-tag">◈ Annual Report · {year}</div>
                    <h2 className="company-name">{company}</h2>
                </div>
                <button className="btn-reset" onClick={onReset}>← New Report</button>
            </div>

            {/* Sentiment Banner */}
            <div className={`sentiment-banner ${sentiment}`}>
                <span className="sentiment-icon">{sentimentIcon}</span>
                <div className="sentiment-text">
                    <h3>Overall Sentiment — {sentiment.toUpperCase()}</h3>
                    <p>{sentimentSummary}</p>
                </div>
            </div>

            {/* Key Stats */}
            <div className="stats-row">
                {stats.map((s, i) => (
                    <div className="stat-card" key={i}>
                        <div className="stat-label">{s.label}</div>
                        <div className="stat-value">{s.value}</div>
                        <div className={`stat-delta ${s.dir}`}>{s.delta}</div>
                    </div>
                ))}
            </div>

            {/* Overview */}
            <div className="card">
                <div className="card-title"><span>📋</span> Company Overview</div>
                <p className="overview-text">{overview}</p>
            </div>

            {/* Strengths + Risks */}
            <div className="two-col">
                <div className="card">
                    <div className="card-title"><span>✦</span> Strengths</div>
                    <div className="item-list">
                        {strengths.map((s, i) => (
                            <div className="strength-item" key={i}>
                                <div className="item-dot" />
                                <span>{s}</span>
                            </div>
                        ))}
                    </div>
                </div>

                <div className="card">
                    <div className="card-title"><span>⚠</span> Risks</div>
                    <div className="item-list">
                        {risks.map((r, i) => (
                            <div className="risk-item" key={i}>
                                <div className="item-dot" />
                                <span>{r}</span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* BS Detector + Red Flags */}
            <div className="two-col">
                <div className="card bs-card">
                    <div className="card-title"><span>🔍</span> BS Detector</div>
                    <div className="bs-score-row">
                        <div className="bs-score">{bsScore}</div>
                        <div className="bs-label">
                            <strong>{bsLabel}</strong><br />
                            Vague language, buzzwords, and claims<br />without numbers detected.
                        </div>
                    </div>
                    <div className="bs-bar-track">
                        <div className="bs-bar-fill" style={{ width: `${bsScore}%` }} />
                    </div>
                    <div className="item-list">
                        {redFlags.map((f, i) => (
                            <div className="flag-item" key={i}>
                                <div className="item-dot" />
                                <span>{f}</span>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Consistency Check */}
                <div className="card">
                    <div className="card-title"><span>⚖</span> Consistency Check</div>
                    <p style={{ fontSize: 13, color: 'var(--text-3)', marginBottom: 16, fontFamily: 'var(--font-mono)' }}>
                        Narrative vs. numbers verification
                    </p>
                    <div className="consistency-list">
                        {consistency.map((c, i) => (
                            <div className="consistency-item" key={i}>
                                <span style={{ fontSize: 16 }}>
                                    {c.verdict === 'match' ? '✓' : c.verdict === 'mismatch' ? '✗' : '?'}
                                </span>
                                <span className="consistency-claim">{c.claim}</span>
                                <span className={`consistency-verdict verdict-${c.verdict}`}>
                                    {c.label}
                                </span>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* Section Deep-Dives */}
            <div className="card">
                <div className="card-title"><span>📑</span> Section Summaries</div>
                <div className="sections-grid">
                    {sections.map((s, i) => (
                        <div className="section-card" key={i}>
                            <div className="section-heading">{s.heading}</div>
                            <p className="section-summary">{s.summary}</p>
                        </div>
                    ))}
                </div>
            </div>

        </div>
    );
}