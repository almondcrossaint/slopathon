import { useState, useRef } from "react";

const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";

const LOADING_STEPS = [
    "Uploading PDF...",
    "Extracting text from report...",
    "Chunking sections...",
    "Analyzing with AI...",
    "Generating insights...",
];

export default function UploadForm({ setAnalysis, setLoading, loading }) {
    const [dragging, setDragging] = useState(false);
    const [file, setFile] = useState(null);
    const [url, setUrl] = useState("");
    const [step, setStep] = useState(0);
    const inputRef = useRef();

    const handleDrop = (e) => {
        e.preventDefault();
        setDragging(false);
        const f = e.dataTransfer.files[0];
        if (f?.type === "application/pdf") setFile(f);
    };

    const handleFileChange = (e) => {
        const f = e.target.files[0];
        if (f) setFile(f);
    };

    const canSubmit = file || url.trim().length > 0;

    const handleAnalyze = async () => {
        setLoading(true);
        setStep(0);

        try {
            // Step 1: Upload
            setStep(1);
            const formData = new FormData();
            formData.append("file", file);
            const uploadRes = await fetch(`${API_BASE}/upload-report`, {
                method: "POST",
                body: formData,
            });
            if (!uploadRes.ok) {
                const err = await uploadRes.json();
                throw new Error(err.detail || "Upload failed");
            }
            const { file_id } = await uploadRes.json();

            // Steps 2-5: Analyze (long-running — advance steps while waiting)
            const stepInterval = setInterval(() => {
                setStep((s) => (s < LOADING_STEPS.length ? s + 1 : s));
            }, 1800);

            const analyzeRes = await fetch(`${API_BASE}/analyze-report`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ file_id }),
            });
            clearInterval(stepInterval);

            if (!analyzeRes.ok) {
                const err = await analyzeRes.json();
                throw new Error(err.detail || "Analysis failed");
            }

            const analysis = await analyzeRes.json();
            setStep(LOADING_STEPS.length);
            setAnalysis(analysis);
        } catch (err) {
            alert(`Error: ${err.message}`);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="upload-page">
            <div className="upload-hero">
                <h1>
                    Decode any <em>annual report</em> in seconds.
                </h1>
                <p>
                    Upload a PDF or paste a link. Our AI reads 200+ pages, extracts what
                    matters, and gives you a plain-English breakdown — strengths, risks,
                    red flags, and a consistency check.
                </p>
            </div>

            {loading ? (
                <div className="loading-overlay">
                    <div className="loading-ring" />
                    <div className="loading-steps">
                        {LOADING_STEPS.map((s, i) => (
                            <div
                                key={i}
                                className={`loading-step ${step === i + 1 ? "active" : ""}`}
                            >
                                {step > i + 1 ? "✓ " : step === i + 1 ? "→ " : "  "}
                                {s}
                            </div>
                        ))}
                    </div>
                </div>
            ) : (
                <div className="dropzone-wrapper">
                    {/* Drop Zone */}
                    <div
                        className={`dropzone ${dragging ? "dragging" : ""} ${file ? "has-file" : ""}`}
                        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                        onDragLeave={() => setDragging(false)}
                        onDrop={handleDrop}
                        onClick={() => inputRef.current.click()}
                    >
                        <input
                            ref={inputRef}
                            type="file"
                            accept=".pdf"
                            style={{ display: "none" }}
                            onChange={handleFileChange}
                        />
                        <span className="drop-icon">{file ? "📄" : "⬆︎"}</span>
                        {file ? (
                            <div className="file-name">{file.name}</div>
                        ) : (
                            <>
                                <div className="drop-label">
                                    <strong>Drop a PDF</strong> or click to browse
                                </div>
                                <div className="drop-sub">Annual reports, 10-Ks, ARAs — up to 50MB</div>
                            </>
                        )}
                    </div>

                    {/* OR divider */}
                    <div className="or-divider">or paste a link</div>

                    {/* URL Input */}
                    <div className="url-row">
                        <input
                            className="url-input"
                            type="url"
                            placeholder="https://company.com/annual-report-2024.pdf"
                            value={url}
                            onChange={(e) => setUrl(e.target.value)}
                        />
                    </div>

                    {/* Analyze Button */}
                    <button
                        className="btn-analyze"
                        disabled={!canSubmit}
                        onClick={handleAnalyze}
                    >
                        Analyze Report →
                    </button>
                </div>
            )}
        </div>
    );
}