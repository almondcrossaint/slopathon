import { useState, useRef, useEffect } from "react";

// Mock analysis for demo — replace with real API calls
const MOCK_ANALYSIS = {
    company: "Reliance Industries Ltd.",
    year: "FY 2024",
    sentiment: "bullish",
    sentimentSummary:
        "Strong revenue diversification across O2C, Retail, and Jio segments signals resilience. Capital allocation toward green energy is a long-term positive.",
    stats: [
        { label: "Revenue", value: "₹9.74L Cr", delta: "+10.8% YoY", dir: "up" },
        { label: "Net Profit", value: "₹69,621 Cr", delta: "+7.2% YoY", dir: "up" },
        { label: "EBITDA Margin", value: "17.3%", delta: "-0.4pp", dir: "down" },
        { label: "Debt / Equity", value: "0.38x", delta: "Stable", dir: "up" },
    ],
    overview:
        "Reliance Industries remains India's largest conglomerate by revenue, with significant exposure to oil-to-chemicals (O2C), the Jio digital platform, and an expanding organized retail footprint. FY24 saw steady growth driven by consumer businesses offsetting softer refining margins. Management continues to pivot toward green hydrogen and renewable energy with committed capex of ₹75,000 Cr over 5 years.",
    strengths: [
        "Jio platforms grew ARPU by 8%, demonstrating pricing power in telecom.",
        "Retail segment crossed ₹3L Cr revenue, now the largest organized retailer in India.",
        "Diversified cash flows reduce single-sector risk meaningfully.",
        "Strong balance sheet with net debt declining for the third consecutive year.",
    ],
    risks: [
        "Refining margins remain vulnerable to global crude price volatility.",
        "Green energy capex is massive — execution risk over 5-year horizon is non-trivial.",
        "Competitive pressure in telecom from Airtel's premium subscriber gains.",
        "Regulatory risk in retail expansion (FDI norms, state-level compliance).",
    ],
    redFlags: [
        "Management uses 'transformative' and 'world-class' 43 times without specific benchmarks.",
        "Green hydrogen targets lack unit economics disclosure.",
        "Related-party transactions with Jio Financial Services require scrutiny.",
    ],
    bsScore: 62,
    bsLabel: "Moderate Spin",
    sections: [
        {
            heading: "Business Model",
            summary:
                "Three-engine model: O2C (cash engine), Jio (growth engine), and Retail (scale engine). Each segment has clear market leadership or a credible path to it.",
        },
        {
            heading: "Risk Factors",
            summary:
                "Primary risks are macro (crude, INR volatility) and execution (green energy). Competitive risks in telecom are understated in management commentary.",
        },
        {
            heading: "Management Discussion",
            summary:
                "Tone is optimistic but strategic clarity is strong in digital and retail. O2C guidance is vague. Governance disclosures improved vs FY23.",
        },
        {
            heading: "Capital Allocation",
            summary:
                "₹75,000 Cr committed to new energy over 5 years. Retail capex at ~₹8,000 Cr. Buyback of ₹10,000 Cr signals confidence in valuation.",
        },
    ],
    consistency: [
        {
            claim: "Management: 'Strong margin expansion in O2C'",
            verdict: "mismatch",
            label: "Mismatch",
        },
        {
            claim: "Management: 'Jio ARPU growing strongly'",
            verdict: "match",
            label: "Verified ✓",
        },
        {
            claim: "Management: 'Retail reaching profitability faster than expected'",
            verdict: "unclear",
            label: "Unclear",
        },
    ],
};

const LOADING_STEPS = [
    "Uploading report to S3...",
    "Extracting text via Lambda...",
    "Chunking sections...",
    "Calling Bedrock for analysis...",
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

        for (let i = 0; i < LOADING_STEPS.length; i++) {
            await new Promise((r) => setTimeout(r, 900));
            setStep(i + 1);
        }

        await new Promise((r) => setTimeout(r, 600));
        setAnalysis(MOCK_ANALYSIS);
        setLoading(false);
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