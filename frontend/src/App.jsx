import React, { useState } from "react";
import AnalysisDashboard from "./components/AnalysisDashboard";
import UploadForm from "./components/UploadForm";

export default function App() {
  const [analysis, setAnalysis] = useState(null);

  return (
    <main>
      <h1>Annual Report Analyzer</h1>
      {analysis === null ? (
        <UploadForm onAnalysisReady={setAnalysis} />
      ) : (
        <>
          <AnalysisDashboard analysis={analysis} />
          <button onClick={() => setAnalysis(null)}>Analyze another report</button>
        </>
      )}
    </main>
  );
}
