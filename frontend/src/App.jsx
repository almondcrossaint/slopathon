import { useState } from "react";
import UploadForm from "./components/UploadForm";
import AnalysisDashboard from "./components/AnalysisDashboard";
import "./App.css";

export default function App() {
    const [analysis, setAnalysis] = useState(null);
    const [loading, setLoading] = useState(false);

    return (
        <div className="app">
            <header className="header">
                <div className="header-inner">
                    <div className="logo">
                        <span className="logo-icon">◈</span>
                        <span className="logo-text">KIRO<em>lens</em></span>
                    </div>
                    <nav className="nav">
                        <span>Annual Report Analyzer</span>
                    </nav>
                </div>
            </header>

            <main className="main">
                {!analysis ? (
                    <UploadForm setAnalysis={setAnalysis} setLoading={setLoading} loading={loading} />
                ) : (
                    <AnalysisDashboard analysis={analysis} onReset={() => setAnalysis(null)} />
                )}
            </main>

            <footer className="footer">
                <span>Powered by AWS Bedrock · S3 · Lambda</span>
            </footer>
        </div>
    );
}