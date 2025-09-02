# Obsidian Knowledge Searcher MCP - Specifications

## Overview
The Obsidian Knowledge Searcher MCP is a simple MCP server built with `from mcp.server.fastmcp import FastMCP`.  
It provides LLM-powered access to meeting transcripts stored in an Obsidian vault. Each meeting is a folder containing multiple markdown files.  
The server exposes two main functions for searching and retrieving transcripts.

---

## Folder Structure
Each meeting has a folder named:

`YYYY-MM-DD HH-mm-ss <name of meeting>`

where:

Inside each folder, the important files are:
- `<basename>_Summary.md` → meeting notes/summary
- `<basename>_Optim.md` → detailed transcript

Example:
2025-08-05 10-00-50 AIC Partner Data Model Discussion/
├─ 2025-08-05 10-00-50 AIC Partner Data Model Discussion_Summary.md
├─ 2025-08-05 10-00-50 AIC Partner Data Model Discussion_Optim.md




---

## Functions

### 1. Get Interesting Transcripts
- **Input:** customer name, user query
- **Process:**
    1. Uses bases_list.py filtering logic to find all summary pages (`*_Summary.md`) for the given customer by filtering on `customer == "{customer}"` field in file frontmatter.
    2. Performs keyword search through summary content to find meetings containing the query terms.
    3. Returns relevant meetings based on content matching.
- **Output:** JSON with list of relevant meetings containing `meeting_id`, `title`, and `obsidian_link`.

### 2. Get Full Transcripts
- **Input:** list of meeting identifiers (from function 1).
- **Process:** Uses glob search (`**/{meeting_id}`) to find meeting folders recursively in vault, then loads the corresponding `_Optim.md` transcript from each folder.
- **Output:** JSON with list of transcripts containing `meeting_id` and `content` (or `error` if not found).

---

## Key Requirements
- Search is **by customer** only (uses `customer` field in file frontmatter).
- Meeting identifier is the folder name.
- `_Summary.md` is used for selection, `_Optim.md` is used for retrieval.
- Server returns results as Obsidian links (`[[basename]]`).
- Supports nested folder structures (meetings can be in year/month/day subdirectories).
- Read-only: no modifications to the vault.
- Optimized JSON output for LLM consumption (minimal metadata).

---

## Purpose
The MCP server enables agent workflows to:
1. Identify which meetings are relevant to a query.
2. Retrieve the full transcripts for deeper analysis.  



---

## Implementation Notes
- Uses existing bases_list.py filtering logic for robust customer-based search
- Fallback search method if bases filtering fails
- Supports both existing customer base files and dynamic temporary base creation
- Keyword-based relevance matching (can be enhanced with LLM-based analysis)

---

## Test Cases
1. **Search test**: customer "AIC" with query "Minh Duc" → returns relevant meeting list
2. **Retrieval test**: get full transcripts for ["2025-08-05 10-00-50 AIC Partner Data Model Discussion"] → returns transcript content