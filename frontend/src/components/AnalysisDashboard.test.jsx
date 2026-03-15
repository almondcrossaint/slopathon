import React from "react";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import AnalysisDashboard from "./AnalysisDashboard";

const BASE_ANALYSIS = {
  company_name: "Acme",
  year: "2023",
  overview: "Strong year overall.",
  strengths: ["Revenue growth", "Market expansion"],
  risks: ["Supply chain issues"],
  red_flags: [],
  credibility_score: 8,
  credibility_reason: "Narrative aligns with financials.",
  created_at: "2024-01-01T00:00:00+00:00",
};

// ---------------------------------------------------------------------------
// Test 1: All sections render with a full Analysis object
// ---------------------------------------------------------------------------

test("renders all sections with a full Analysis object", () => {
  render(<AnalysisDashboard analysis={BASE_ANALYSIS} />);

  expect(screen.getByText("Strong year overall.")).toBeInTheDocument();
  expect(screen.getByText("Revenue growth")).toBeInTheDocument();
  expect(screen.getByText("Supply chain issues")).toBeInTheDocument();
  expect(screen.getByText(/8/)).toBeInTheDocument();
  expect(screen.getByText("Narrative aligns with financials.")).toBeInTheDocument();
});

// ---------------------------------------------------------------------------
// Test 2: red_flags section applies distinct styling when non-empty
// ---------------------------------------------------------------------------

test("red_flags section has warning styling when non-empty", () => {
  const analysis = { ...BASE_ANALYSIS, red_flags: ["Overstated revenue"] };
  render(<AnalysisDashboard analysis={analysis} />);

  const section = screen.getByTestId("red-flags-section");
  expect(section).toHaveStyle({ backgroundColor: "#fff3cd" });
  expect(screen.getByText("Overstated revenue")).toBeInTheDocument();
});

// ---------------------------------------------------------------------------
// Test 3: red_flags section renders normally when empty
// ---------------------------------------------------------------------------

test("red_flags section renders without warning styling when empty", () => {
  render(<AnalysisDashboard analysis={BASE_ANALYSIS} />);

  const section = screen.getByTestId("red-flags-section");
  expect(section).not.toHaveStyle({ backgroundColor: "#fff3cd" });
  expect(screen.getByText("No red flags identified.")).toBeInTheDocument();
});
