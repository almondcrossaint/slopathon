# Requirements Document

## Introduction

The AI Annual Report Analyzer is a web application that allows retail investors and analysts to upload a company's annual report PDF and receive a plain-English structured analysis in seconds. The system extracts text from the PDF, chunks it by section, runs LLM-based analysis via Amazon Bedrock, and returns an overview, strengths, risks, red flags, and a credibility score that cross-checks management's narrative against the actual financial numbers.

## Glossary

- **System**: The AI Annual Report Analyzer web application and its backend services.
- **User**: A retail investor or analyst interacting with the web application.
- **Report**: A company's annual report PDF uploaded by the User, identified by company name and fiscal year.
- **Analysis**: The structured output produced by the System after processing a Report, containing overview, strengths, risks, red flags, credibility score, and credibility reason.
- **Credibility_Score**: A numeric score from 1 to 10 that reflects how well management's narrative in the Report aligns with the reported financial data.
- **PDF_Extractor**: The component responsible for downloading a PDF from S3 and extracting its full text.
- **Chunker**: The component responsible for splitting extracted text into sections based on detected headings.
- **Section_Summarizer**: The component that calls Amazon Bedrock to summarize each text chunk and extract risks, opportunities, and financial numbers.
- **Consolidator**: The component that calls Amazon Bedrock with all section summaries to produce the final Analysis JSON.
- **Upload_Handler**: The Lambda function that accepts a PDF upload, stores it in S3, and saves Report metadata to DynamoDB.
- **Analysis_Handler**: The Lambda function that orchestrates the full analysis pipeline.
- **Query_Handler**: The Lambda function that retrieves a cached Analysis from DynamoDB.
- **Store**: Amazon DynamoDB, used to persist Report metadata and Analysis results.
- **Object_Store**: Amazon S3, used to store uploaded PDF files.
- **LLM**: Amazon Bedrock, used to run language model inference for section summarization and consolidation.

---

## Requirements

### Requirement 1: PDF Upload

**User Story:** As a retail investor, I want to upload a company's annual report PDF, so that the system can process it for analysis.

#### Acceptance Criteria

1. WHEN a User submits a valid PDF file via POST /upload-report, THE Upload_Handler SHALL store the file in the Object_Store under the key `reports/{company_name}_{year}.pdf`.
2. WHEN a User submits a valid PDF file via POST /upload-report, THE Upload_Handler SHALL save a Report record to the Store containing company_name, year, s3_key, and uploaded_at timestamp.
3. WHEN a User submits a valid PDF file via POST /upload-report, THE Upload_Handler SHALL return the s3_key to the caller.
4. IF the uploaded file is not a PDF, THEN THE Upload_Handler SHALL return an error response with HTTP status 400 and a descriptive message.
5. IF the Object_Store write fails, THEN THE Upload_Handler SHALL return an error response with HTTP status 500 and a descriptive message.
6. THE Upload_Handler SHALL accept PDF files up to 50 MB in size.

---

### Requirement 2: Text Extraction and Chunking

**User Story:** As a retail investor, I want the system to parse the annual report into meaningful sections, so that each section can be analyzed in context.

#### Acceptance Criteria

1. WHEN an analysis is triggered, THE PDF_Extractor SHALL download the PDF from the Object_Store using the provided s3_key and extract the full text content.
2. WHEN full text has been extracted, THE Chunker SHALL split the text into sections by detecting headings including: "Business Overview", "Risk Factors", "Management Discussion and Analysis", and "Financial Highlights".
3. IF a recognized heading is not present in the PDF, THEN THE Chunker SHALL treat the entire extracted text as a single section.
4. IF the PDF_Extractor cannot extract readable text from the PDF, THEN THE Analysis_Handler SHALL return an error response with HTTP status 422 and a descriptive message.

---

### Requirement 3: Section Summarization

**User Story:** As a retail investor, I want each section of the report summarized by AI, so that I get focused insights per topic area.

#### Acceptance Criteria

1. WHEN a text chunk is available, THE Section_Summarizer SHALL call the LLM with the prompt: "Summarize this section in 4 lines. Extract explicit risks, opportunities, and financial numbers."
2. THE Section_Summarizer SHALL process each chunk independently and collect all section summaries before consolidation.
3. IF the LLM call for a section fails, THEN THE Section_Summarizer SHALL retry the call once before marking that section as unavailable.
4. IF a section is marked unavailable after retry, THEN THE Consolidator SHALL proceed with the remaining available section summaries.

---

### Requirement 4: Analysis Consolidation

**User Story:** As a retail investor, I want a single consolidated analysis of the full report, so that I can understand the company at a glance.

#### Acceptance Criteria

1. WHEN all section summaries are collected, THE Consolidator SHALL call the LLM with the prompt: "Given these section summaries, return a JSON with overview, strengths, risks, red_flags, credibility_score, credibility_reason."
2. THE Consolidator SHALL parse the LLM response into an Analysis object containing: company_name, year, overview (string), strengths (list of strings), risks (list of strings), red_flags (list of strings), credibility_score (number 1–10), credibility_reason (string), and created_at timestamp.
3. IF the LLM response cannot be parsed into a valid Analysis object, THEN THE Consolidator SHALL retry the LLM call once with an explicit JSON schema instruction.
4. THE Consolidator SHALL instruct the LLM to evaluate whether management's narrative aligns with reported financial data when computing the credibility_score.
5. WHEN the credibility_score is below 5, THE Consolidator SHALL ensure the credibility_reason explicitly describes the specific discrepancy between narrative and financial data.

---

### Requirement 5: Analysis Storage and Return

**User Story:** As a retail investor, I want the analysis result saved so I can retrieve it later without waiting for reprocessing.

#### Acceptance Criteria

1. WHEN a valid Analysis object is produced, THE Analysis_Handler SHALL store it in the Store keyed by company_name and year.
2. WHEN the Analysis is stored, THE Analysis_Handler SHALL return the full Analysis JSON to the caller with HTTP status 200.
3. IF the Store write fails, THEN THE Analysis_Handler SHALL still return the Analysis JSON to the caller and log the storage error.

---

### Requirement 6: Cached Analysis Retrieval

**User Story:** As a retail investor, I want to retrieve a previously generated analysis instantly, so that I don't have to wait for reprocessing.

#### Acceptance Criteria

1. WHEN a GET /analysis/{company}/{year} request is received, THE Query_Handler SHALL query the Store for an existing Analysis matching the given company_name and year.
2. WHEN a matching Analysis is found, THE Query_Handler SHALL return the Analysis JSON with HTTP status 200.
3. IF no matching Analysis is found, THEN THE Query_Handler SHALL return an error response with HTTP status 404 and a descriptive message.

---

### Requirement 7: Analysis Trigger

**User Story:** As a retail investor, I want to trigger analysis on a previously uploaded report, so that I can get results after uploading.

#### Acceptance Criteria

1. WHEN a POST /analyze-report request is received with a valid s3_key, THE Analysis_Handler SHALL execute the full pipeline: PDF extraction, chunking, section summarization, and consolidation.
2. WHEN a POST /analyze-report request is received for a company_name and year that already has a stored Analysis, THE Analysis_Handler SHALL return the cached Analysis without re-running the pipeline.
3. IF the s3_key provided does not correspond to an existing object in the Object_Store, THEN THE Analysis_Handler SHALL return an error response with HTTP status 404 and a descriptive message.

---

### Requirement 8: Analysis Dashboard Display

**User Story:** As a retail investor, I want to view the analysis in a structured dashboard, so that I can quickly understand the company's strengths, risks, and credibility.

#### Acceptance Criteria

1. WHEN an Analysis is returned to the frontend, THE System SHALL display the overview, strengths, risks, red_flags, credibility_score, and credibility_reason as distinct sections.
2. THE System SHALL display the credibility_score as a numeric value between 1 and 10 alongside the credibility_reason.
3. WHEN red_flags is a non-empty list, THE System SHALL visually distinguish the red flags section from the strengths and risks sections.
