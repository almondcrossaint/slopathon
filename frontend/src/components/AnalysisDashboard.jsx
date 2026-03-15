export default function AnalysisDashboard({ analysis, onReset }) {
    // Support both the real API shape and the richer mock shape
    const company = analysis.company || "Annual Report";
    const year = analysis.year || "";
    const overview = analysis.overview || analysis.company_overview || "";
    const strengths = analysis.strengths || [];
    const risks = analysis.risks || [];
    const keyInsights = analysis.key_insights || [];
    const redFlags = analysis.redFlags || [];
    const sections = analysis.sections || [];
    const consistency = analysis.consistency || [];
    const stats = analysis.stats || [];
    const sentiment = analysis.sentiment || "neutral";
    const sentimentSummary = analysis.sentimentSummary || "";
    const bsScore = analysis.bsScore ?? null;
    const bsLabel = analysis.bsLabel || "";

    const sentimentIcon = { bullish: "📈", bearish: "📉", neutral: "➡️" }[sentiment] || "➡️";

    return (
        <div className="dashboard">

            {/* ── Header ── */}
            <div className="dash-header">
                <div className="dash-meta">
                    {year && <div className="report-tag">◈ Annual Report · {year}</div>}
                    <h2 className="company-name">{company}</h2>
                </div>
                <button className="btn-reset" onClick={onReset}>← New Report</button>
            </div>

            {/* ── Sentiment Banner (only if sentiment data exists) ── */}
            {sentimentSummary && (
                <div className={`sentiment-banner ${sentiment}`}>
                    <span className="sentiment-icon">{sentimentIcon}</span>
                    <div className="sentiment-text">
                        <h3>Overall Sentiment — {sentiment.toUpperCase()}</h3>
                        <p>{sentimentSummary}</p>
                    </div>
                </div>
            )}

            {/* ── Key Stats (only if present) ── */}
            {stats.length > 0 && (
                <div className="stats-row">
                    {stats.map((s, i) => (
                        <div className="stat-card" key={i}>
                            <div className="stat-label">{s.label}</div>
                            <div className="stat-value">{s.value}</div>
                            <div className={`stat-delta ${s.dir}`}>{s.delta}</div>
                        </div>
                    ))}
                </div>
            )}

            {/* ── Company Overview ── */}
            {overview && (
                <div className="card">
                    <div className="card-title"><span>📋</span> Company Overview</div>
                    <p className="overview-text">{overview}</p>
                </div>
            )}

            {/* ── Strengths + Risks ── */}
            {(strengths.length > 0 || risks.length > 0) && (
                <div className="two-col">
                    {strengths.length > 0 && (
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
                    )}

                    {risks.length > 0 && (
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
                    )}
                </div>
            )}

            {/* ── Key Insights ── */}
            {keyInsights.length > 0 && (
                <div className="card">
                    <div className="card-title"><span>💡</span> Key Insights</div>
                    <div className="item-list">
                        {keyInsights.map((insight, i) => (
                            <div className="strength-item" key={i}>
                                <div className="item-dot" />
                                <span>{insight}</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* ── BS Detector + Red Flags (only if present) ── */}
            {(bsScore !== null || redFlags.length > 0 || consistency.length > 0) && (
                <div className="two-col">
                    {(bsScore !== null || redFlags.length > 0) && (
                        <div className="card bs-card">
                            <div className="card-title"><span>🔍</span> BS Detector</div>
                            {bsScore !== null && (
                                <>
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
                                </>
                            )}
                            {redFlags.length > 0 && (
                                <div className="item-list">
                                    {redFlags.map((f, i) => (
                                        <div className="flag-item" key={i}>
                                            <div className="item-dot" />
                                            <span>{f}</span>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    )}

                    {consistency.length > 0 && (
                        <div className="card">
                            <div className="card-title"><span>⚖</span> Consistency Check</div>
                            <p style={{ fontSize: 13, color: "var(--text-3)", marginBottom: 16, fontFamily: "var(--font-mono)" }}>
                                Narrative vs. numbers verification
                            </p>
                            <div className="consistency-list">
                                {consistency.map((c, i) => (
                                    <div className="consistency-item" key={i}>
                                        <span style={{ fontSize: 16 }}>
                                            {c.verdict === "match" ? "✓" : c.verdict === "mismatch" ? "✗" : "?"}
                                        </span>
                                        <span className="consistency-claim">{c.claim}</span>
                                        <span className={`consistency-verdict verdict-${c.verdict}`}>
                                            {c.label}
                                        </span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ── Section Summaries (only if present) ── */}
            {sections.length > 0 && (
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
            )}

        </div>
    );
}
