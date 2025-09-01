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
- `<basename>_Clean.md` → detailed transcript

Example:
2025-08-05 10-00-50 AIC Partner Data Model Discussion/
├─ 2025-08-05 10-00-50 AIC Partner Data Model Discussion_Summary.md
├─ 2025-08-05 10-00-50 AIC Partner Data Model Discussion_Clean.md




---

## Functions

### 1. Get Interesting Transcripts
- **Input:** customer name, user query
- **Process:**
    1. list all summary pages (`*_Summary.md`) for the given customer. see bases_list.py as example as that filter work, we just need to make the customer field dynamic.
    2. Concatenate the contents of these summary pages. (just add a --- seperator between each between each and highlight which meeting it is at the start) 
    3. Send the concatenated summaries to an LLM with the user query.
    4. LLM returns a list of relevant/interesting meetings.
- **Output:** meeting identifiers + Obsidian links to `_Summary.md` pages that are relevant.

### 2. Get Full Transcripts
- **Input:** list of meeting identifiers (from function 1).
- **Process:** For each meeting, resolve and load the corresponding `_Clean.md` transcript.
- **Output:** the detailed transcripts for those meetings.

---

## Key Requirements
- Search is **by customer** only.
- Meeting identifier is the folder name.
- `_Summary.md` is used for selection, `_Clean.md` is used for retrieval.
- Server returns results as Obsidian links (`[[basename]]`).
- Read-only: no modifications to the vault.

---

## Purpose
The MCP server enables agent workflows to:
1. Identify which meetings are relevant to a query.
2. Retrieve the full transcripts for deeper analysis.  



----
## give me a seperate python script to test it
1. case 1: search for customer "AIC" with query "Minh Duc" -> print the response
2. case 2: get full transcripts for meetings ["2025-08-05 10-00-50 AIC Partner Data Model Discussion"] -> print the response