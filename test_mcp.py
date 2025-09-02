#!/usr/bin/env python3
"""
Test script for the Obsidian Knowledge Searcher MCP server.
"""

from mcp_server import get_interesting_transcripts, get_full_transcripts
import json

def test_case_1():
    """Test case 1: Search for customer 'AIC' with query 'Minh Duc'"""
    print("=" * 60)
    print("TEST CASE 1: Search for customer 'AIC' with query 'Minh Duc'")
    print("=" * 60)
    
    result = get_interesting_transcripts("AIC", "Minh Duc")
    print("Response:")
    print(result)
    print()
    
    # Parse and display key information
    try:
        data = json.loads(result)
        if "relevant_meetings" in data:
            print(f"Summary: {data.get('summary', 'No summary')}")
            print(f"Relevant meetings: {len(data.get('relevant_meetings', []))}")
            print()
            
            for meeting in data.get('relevant_meetings', []):
                print(f"- Meeting: {meeting.get('meeting_id')}")
                print(f"  Title: {meeting.get('title')}")
                print(f"  Link: {meeting.get('obsidian_link')}")
                print()
        else:
            print(f"Error: {data.get('message', 'Unknown error')}")
    except json.JSONDecodeError:
        print("Failed to parse JSON response")
    
    return result

def test_case_2():
    """Test case 2: Get full transcripts for specific meeting"""
    print("=" * 60)
    print("TEST CASE 2: Get full transcripts for meeting")
    print("'2025-08-05 10-00-50 AIC Partner Data Model Discussion'")
    print("=" * 60)
    
    meeting_identifiers = ["2025-08-05 10-00-50 AIC Partner Data Model Discussion"]
    result = get_full_transcripts(meeting_identifiers)
    print("Response:")
    print(result)
    print()
    
    # Parse and display key information
    try:
        data = json.loads(result)
        if "transcripts" in data:
            transcripts = data.get('transcripts', [])
            successful = len([t for t in transcripts if 'content' in t])
            print(f"Total requested: {len(transcripts)}")
            print(f"Successfully retrieved: {successful}")
            print()
            
            for transcript in transcripts:
                print(f"- Meeting: {transcript.get('meeting_id')}")
                if 'content' in transcript:
                    content = transcript.get('content', '')
                    print(f"  Content length: {len(content)} characters")
                    # Show first 200 characters of content
                    if content:
                        preview = content[:200] + "..." if len(content) > 200 else content
                        print(f"  Preview: {preview}")
                else:
                    print(f"  Error: {transcript.get('error', 'Unknown error')}")
                print()
        else:
            print(f"Error: {data.get('message', 'Unknown error')}")
    except json.JSONDecodeError:
        print("Failed to parse JSON response")
    
    return result

def main():
    """Run both test cases"""
    print("Obsidian Knowledge Searcher MCP - Test Script")
    print("=" * 60)
    print()
    
    # Test case 1
    test_case_1()
    
    print("\n" + "=" * 60 + "\n")
    
    # Test case 2
    test_case_2()
    
    print("=" * 60)
    print("Test script completed")

if __name__ == "__main__":
    main()