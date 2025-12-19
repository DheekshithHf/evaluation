import os
from typing import List, Dict
from llama_index.core import Document

def load_prompt(filename: str) -> str:
    """
    Loads a prompt template from the 'prompts' directory (agents/prompts).
    """
    # Get the path to the agents directory
    agents_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    prompt_path = os.path.join(agents_dir, "prompts", filename)
    
    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
        
    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read()

def format_code_context(documents: List[Document]) -> str:
    """
    Formats a list of documents into a structured Markdown/XML block for Specialist Agents.
    """
    if not documents:
        return "<codebase_context>\n  (No files provided)\n</codebase_context>"

    formatted_output = "<codebase_context>\n"
    for doc in documents:
        file_path = doc.metadata.get('file_name', 'unknown_file')
        formatted_output += f'  <file path="{file_path}">\n'
        formatted_output += f'```python\n{doc.text}\n```\n'
        formatted_output += "  </file>\n"
    formatted_output += "</codebase_context>"
    return formatted_output

def format_agent_findings(execution_results: List[Dict]) -> str:
    """
    Formats the raw JSON results from specialist agents into a readable summary for the Reporter Agent.
    """
    summary = ""
    for agent_result in execution_results:
        agent_name = agent_result.get("agent_name", "Unknown Agent")
        summary += f"\n=== REPORT FROM {agent_name} ===\n"
        summary += f"Summary: {agent_result.get('overall_summary', 'N/A')}\n"
        summary += f"Rule Adherence: {agent_result.get('rule_adherence_summary', 'N/A')}\n"
        
        findings = agent_result.get("detailed_findings", [])
        if not findings:
            summary += "  (No specific findings recorded)\n"
        
        for idx, finding in enumerate(findings, 1):
            cat = finding.get('category', 'INFO')
            stmt = finding.get('statement', 'No statement')
            fname = finding.get('file_name', 'N/A')
            code = finding.get('code_snippet', '')
            
            summary += f"  {idx}. [{cat}] {stmt}\n"
            summary += f"     File: {fname}\n"
            # Truncate code slightly to save tokens, but keep enough for context
            summary += f"     Proof: {code[:300]}...\n" 
            
    return summary