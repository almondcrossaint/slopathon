import React, { useState } from "react";

const API_URL = process.env.REACT_APP_API_URL || "";

/**
 * UploadForm — collects a PDF file, company name, and year,
 * uploads to /upload-report, then triggers /analyze-report.
 * Calls onAnalysisReady(analysis) on success.
 */
export default function UploadForm({ onAnalysisReady }) {
  const [file, setFile] = useState(null);
  const [companyName, setCompanyName] = useState("");
  const [year, setYear] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      // Step 1: upload PDF
      const formData = new FormData();
      formData.append("file", file);
      formData.append("company_name", companyName);
      formData.append("year", year);

      const uploadRes = await fetch(`${API_URL}/upload-report`, {
        method: "POST",
        body: formData,
      });

      if (!uploadRes.ok) {
        const err = await uploadRes.json();
        throw new Error(err.error || "Upload failed");
      }

      const { s3_key } = await uploadRes.json();

      // Step 2: trigger analysis
      const analyzeRes = await fetch(`${API_URL}/analyze-report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ s3_key, company_name: companyName, year }),
      });

      if (!analyzeRes.ok) {
        const err = await analyzeRes.json();
        throw new Error(err.error || "Analysis failed");
      }

      const analysis = await analyzeRes.json();
      onAnalysisReady(analysis);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} aria-label="Upload annual report">
      <div>
        <label htmlFor="file">Annual Report PDF</label>
        <input
          id="file"
          type="file"
          accept="application/pdf"
          required
          onChange={(e) => setFile(e.target.files[0])}
        />
      </div>

      <div>
        <label htmlFor="company_name">Company Name</label>
        <input
          id="company_name"
          type="text"
          value={companyName}
          required
          onChange={(e) => setCompanyName(e.target.value)}
        />
      </div>

      <div>
        <label htmlFor="year">Year</label>
        <input
          id="year"
          type="text"
          value={year}
          required
          onChange={(e) => setYear(e.target.value)}
        />
      </div>

      {error && <p role="alert" style={{ color: "red" }}>{error}</p>}

      <button type="submit" disabled={loading}>
        {loading ? "Analyzing…" : "Upload & Analyze"}
      </button>
    </form>
  );
}
