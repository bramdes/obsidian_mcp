from __future__ import annotations
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from mcp.server.fastmcp import FastMCP
import yaml
import json

# Import the existing bases functionality
from bases_list import select_from_base, collect_file_props, eval_filters

app = FastMCP("Obsidian Knowledge Searcher")

# Configuration - update these paths as needed
VAULT_DIR = r"C:\Proj\Obsidian Vault"

def find_customer_base_file(customer: str, vault_dir: str = VAULT_DIR) -> str:
    """Find the base file for a given customer"""
    # Try to find existing base file for customer
    customer_base_path = Path(vault_dir) / "3- Projects" / customer / f"{customer} Base.base"
    
    if customer_base_path.exists():
        return str(customer_base_path)
    
    # If not found, create a temporary one
    base_config = {
        'views': [{
            'type': 'table',
            'name': 'Table',
            'filters': {
                'and': [
                    f'customer == "{customer}"'
                ]
            },
            'order': ['file.name'],
            'sort': [{'property': 'file.name', 'direction': 'DESC'}]
        }]
    }
    
    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.base', delete=False)
    yaml.dump(base_config, temp_file, default_flow_style=False)
    temp_file.close()
    return temp_file.name

def find_customer_meetings(customer: str, vault_dir: str = VAULT_DIR) -> List[Dict[str, Any]]:
    """Find all *_Summary.md files for a given customer using bases_list logic"""
    try:
        # Find or create base configuration
        base_file = find_customer_base_file(customer, vault_dir)
        temp_file_created = not Path(vault_dir, "3- Projects", customer, f"{customer} Base.base").exists()
        
        try:
            # Use the existing bases selection logic
            result = select_from_base(vault_dir, base_file, 'Table', -1, 'json', 'basename')
            meeting_data = json.loads(result)
            
            meetings = []
            for item in meeting_data:
                file_path = Path(vault_dir) / item['_path']
                # Only include Summary files
                if file_path.exists() and file_path.stem.endswith('_Summary'):
                    # Extract folder name from path
                    folder_name = file_path.parent.name
                    meetings.append({
                        'folder_name': folder_name,
                        'meeting_name': file_path.stem.replace('_Summary', ''),
                        'summary_path': file_path,
                        'customer': customer,
                        'file_data': item
                    })
            
            return meetings
            
        finally:
            # Clean up temporary file if we created one
            if temp_file_created:
                try:
                    os.unlink(base_file)
                except:
                    pass
                
    except Exception as e:
        # Fallback to simple folder-based search if bases logic fails
        return find_customer_meetings_fallback(customer, vault_dir)

def find_customer_meetings_fallback(customer: str, vault_dir: str = VAULT_DIR) -> List[Dict[str, Any]]:
    """Fallback method to find customer meetings by folder name matching"""
    root = Path(vault_dir)
    meetings = []
    
    # Pattern to match meeting folder names: YYYY-MM-DD HH-mm-ss <name>
    folder_pattern = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2} (.+)$')
    
    for folder in root.rglob("*"):
        if not folder.is_dir():
            continue
            
        match = folder_pattern.match(folder.name)
        if not match:
            continue
            
        meeting_name = match.group(1)
        # Check if customer name is in the meeting name (case insensitive)
        if customer.lower() not in meeting_name.lower():
            continue
            
        # Look for Summary file
        summary_file = None
        for file in folder.iterdir():
            if file.name.endswith('_Summary.md'):
                summary_file = file
                break
                
        if summary_file and summary_file.exists():
            meetings.append({
                'folder_name': folder.name,
                'meeting_name': meeting_name,
                'summary_path': summary_file,
                'customer': customer
            })
    
    return meetings

def get_meeting_summaries_content(meetings: List[Dict[str, Any]]) -> str:
    """Concatenate all summary contents with separators"""
    content_parts = []
    
    for meeting in meetings:
        try:
            summary_content = meeting['summary_path'].read_text(encoding='utf-8', errors='ignore')
            content_parts.append(f"# Meeting: {meeting['folder_name']}\n\n{summary_content}")
        except Exception as e:
            content_parts.append(f"# Meeting: {meeting['folder_name']}\n\nError reading file: {str(e)}")
    
    return "\n\n---\n\n".join(content_parts)

@app.tool()
def get_interesting_transcripts(customer: str, query: str) -> str:
    """
    Find relevant meeting transcripts for a customer based on a query.
    
    Args:
        customer: The customer name to filter meetings by
        query: The user's search query to find relevant meetings
    
    Returns:
        JSON string containing relevant meeting identifiers and Obsidian links
    """
    try:
        # Step 1: Find all customer meetings
        meetings = find_customer_meetings(customer)
        
        if not meetings:
            return json.dumps({
                "status": "success",
                "message": f"No meetings found for customer: {customer}",
                "meetings": []
            })
        
        # Step 2: Get concatenated summaries
        summaries_content = get_meeting_summaries_content(meetings)
        
        # Step 3: Use LLM to analyze and find relevant meetings
        # For now, we'll do a simple keyword search as a placeholder
        # In a real implementation, you'd send to an LLM here
        relevant_meetings = []
        query_lower = query.lower()
        
        for meeting in meetings:
            try:
                summary_content = meeting['summary_path'].read_text(encoding='utf-8', errors='ignore').lower()
                if query_lower in summary_content:
                    relevant_meetings.append({
                        "meeting_id": meeting['folder_name'],
                        "title": meeting['meeting_name'],
                        "obsidian_link": f"[[{meeting['summary_path'].stem}]]"
                    })
            except Exception as e:
                continue
        
        return json.dumps({
            "relevant_meetings": relevant_meetings,
            "summary": f"Found {len(relevant_meetings)} relevant meetings for '{query}' in {customer}'s {len(meetings)} total meetings"
        })
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Error searching transcripts: {str(e)}"
        })

@app.tool()
def get_full_transcripts(meeting_identifiers: List[str]) -> str:
    """
    Retrieve full transcripts for specified meetings.
    
    Args:
        meeting_identifiers: List of meeting folder names
    
    Returns:
        JSON string containing the full transcripts
    """
    try:
        root = Path(VAULT_DIR)
        transcripts = []
        
        for meeting_id in meeting_identifiers:
            # Use glob to find the meeting folder anywhere in the vault
            meeting_folders = list(root.glob(f"**/{meeting_id}"))
            
            # Filter to only directories
            meeting_folders = [f for f in meeting_folders if f.is_dir()]
            
            if not meeting_folders:
                transcripts.append({
                    "meeting_id": meeting_id,
                    "error": f"Meeting folder not found: {meeting_id}"
                })
                continue
            
            # Use the first matching folder (should be unique)
            meeting_folder = meeting_folders[0]
            
            # Look for _Optim.md file
            clean_file = None
            for file in meeting_folder.iterdir():
                if file.name.endswith('_Optim.md'):
                    clean_file = file
                    break
            
            if not clean_file or not clean_file.exists():
                transcripts.append({
                    "meeting_id": meeting_id,
                    "error": f"Clean transcript file not found in: {meeting_id}"
                })
                continue
            
            try:
                transcript_content = clean_file.read_text(encoding='utf-8', errors='ignore')
                transcripts.append({
                    "meeting_id": meeting_id,
                    "content": transcript_content
                })
            except Exception as e:
                transcripts.append({
                    "meeting_id": meeting_id,
                    "error": f"Could not read transcript: {str(e)}"
                })
        
        return json.dumps({
            "transcripts": transcripts
        })
        
    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": f"Error retrieving transcripts: {str(e)}"
        })

if __name__ == "__main__":
    app.run()