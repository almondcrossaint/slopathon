import React from "react";

/**
 * AnalysisDashboard — renders a structured view of an Analysis object.
 * Visually distinguishes the red_flags section when non-empty.
 */
export default function AnalysisDashboard({ analysis }) {
  const {
    company_name,
    year,
    overview,
    strengths,
    risks,
    red_flags,
    credibility_score,
    credibility_reason,
  } = analysis;

  const hasRedFlags = red_flags && red_flags.length > 0;

  return (
    <article aria-label={`Analysis for ${company_name} ${year}`}>
      <h1>{company_name} — {year}</h1>

      <section aria-labelledby="overview-heading">
        <h2 id="overview-heading">Overview</h2>
        <p>{overview}</p>
      </section>

      <section aria-labelledby="strengths-heading">
        <h2 id="strengths-heading">Strengths</h2>
        <ul>
          {strengths.map((s, i) => <li key={i}>{s}</li>)}
        </ul>
      </section>

      <section aria-labelledby="risks-heading">
        <h2 id="risks-heading">Risks</h2>
        <ul>
          {risks.map((r, i) => <li key={i}>{r}</li>)}
        </ul>
      </section>

      <section
        aria-labelledby="red-flags-heading"
        data-testid="red-flags-section"
        style={hasRedFlags ? { backgroundColor: "#fff3cd", border: "1px solid #ffc107", padding: "1rem" } : undefined}
      >
        <h2 id="red-flags-heading">Red Flags</h2>
        {hasRedFlags ? (
          <ul>
            {red_flags.map((f, i) => <li key={i}>{f}</li>)}
          </ul>
        ) : (
          <p>No red flags identified.</p>
        )}
      </section>

      <section aria-labelledby="credibility-heading">
        <h2 id="credibility-heading">Credibility Score</h2>
        <p><strong>{credibility_score}</strong> / 10</p>
        <p>{credibility_reason}</p>
      </section>
    </article>
  );
}
