import os
from typing import List, Optional
from llama_index.core.tools import FunctionTool
from .indexer import IndexerAgent


import subprocess
import json

class FileSystemTools:
    def __init__(self, sandbox_dir: str):
        self.sandbox_dir = sandbox_dir
        self.findings_dir = os.path.join(os.path.dirname(sandbox_dir), '.agent_findings')  # ADD THIS
        self.read_history= set()
        self.exclude_dirs = {
            'venv', '.venv', 'env', '.env', 
            '__pycache__', '.git', 'node_modules', 
            '.idea', '.vscode', 'build', 'dist', 'site-packages','requirements'
        }
        self.exclude_files = {
            'requirements.txt', 
            'Pipfile', 
            'Pipfile.lock',
            'poetry.lock',
            'package-lock.json',
            'yarn.lock'
        }
        os.makedirs(self.findings_dir, exist_ok=True)  # ADD THIS

    def get_read_files(self) -> List[str]:
        """
        Returns the list of files that have been read so far.
        This is for internal use only, not exposed as a tool.
        """
        return list(self.read_history)
    
    def _smart_find(self, partial_path: str) -> str:
        """Helper to find files fuzzily."""

        full_path = os.path.join(self.sandbox_dir, partial_path)
        if os.path.exists(full_path) and os.path.isfile(full_path):
            return full_path

        target_name = os.path.basename(partial_path)
        for root, _, files in os.walk(self.sandbox_dir):
            if target_name in files:
                return os.path.join(root, target_name)
        return None

    

    def list_files(self, directory: str = ".") -> str:
        """List all files to understand structure, excluding venv and system folders."""
        target_dir = os.path.join(self.sandbox_dir, directory)
        if not os.path.exists(target_dir):
            return f"Error: Directory '{directory}' does not exist."
        
        file_list = []
        for root, dirs, files in os.walk(target_dir, topdown=True):
            # Modify dirs in-place to skip excluded folders
            dirs[:] = [d for d in dirs if d not in self.exclude_dirs]
            
            for file in files:
                if file.startswith("."): continue
                if file in self.exclude_files: continue
                rel_path = os.path.relpath(os.path.join(root, file), self.sandbox_dir)
                file_list.append(rel_path)
        
        # Sort for consistent output
        file_list.sort()
        return "\n".join(file_list)
    
    

    def read_code(self, file_paths: List[str]) -> str:
        """
        Read one or more files. Returns Markdown-formatted text with line numbers.
        - If one file: returns up to 10,000 lines.
        - If multiple files: returns up to 1,000 lines per file, with a note if truncated.
        """
        output = []
        max_lines_single = 10000
        max_lines_multi = 1000
        is_single = len(file_paths) == 1

        for file_path in file_paths:
            if file_path in self.read_history:
                output.append(f"## {file_path}\n**SYSTEM NOTE:**You have already read '{file_path}'. This file was skipped to prevent redundant analysis.\n")
                continue
            real_path = self._smart_find(file_path)
            if not real_path:
                output.append(f"## {real_path}\n**Error:** File not found. Use `list_files`.\n")
                continue
            try:
                with open(real_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()
                total_lines = len(lines)
                if is_single:
                    limit = max_lines_single
                else:
                    limit = max_lines_multi
                snippet_lines = lines[:limit]
                numbered_output = [f"{i+1:4d} | {line.rstrip()}" for i, line in enumerate(snippet_lines)]
                md_block = f"## {file_path}\n```python\n" + "\n".join(numbered_output)
                if total_lines > limit:
                    md_block += f"\n... (file truncated at {limit} lines, total lines: {total_lines})"
                md_block += "\n```\n"
                output.append(md_block)

                self.read_history.add(file_path)
            except Exception as e:
                output.append(f"## {file_path}\n**Error reading file:** {e}\n")
        return "\n".join(output)
        
    def get_codebase_metadata(self) -> str:
        """
        Returns codebase metadata (file list, line counts, imports, classes, functions) as JSON.
        """
        try:
            indexer = IndexerAgent(sandbox_dir=self.sandbox_dir)
            repo_map = indexer.index_repo(self.sandbox_dir)
            import json
            return json.dumps(repo_map, indent=2)
        except Exception as e:
            return f"Error generating codebase metadata: {e}"
    
    def store_finding(self, agent_name: str, finding_json: dict) -> str:
        """
        Store a finding for the specified agent (implementation or maintainability).
        Appends to agent-specific JSON file: .agent_findings/{agent_name}.json
        """
        try:
            agent_file = os.path.join(self.findings_dir, f"{agent_name}.json")
            
            # Load existing findings or start with empty list
            if os.path.exists(agent_file):
                with open(agent_file, 'r', encoding='utf-8') as f:
                    findings = json.load(f)
            else:
                findings = []
            
            # Append new finding
            findings.append(finding_json)
            
            # Save back to file
            with open(agent_file, 'w', encoding='utf-8') as f:
                json.dump(findings, f, indent=2)
            
            return f"Finding stored successfully for {agent_name}. Total findings: {len(findings)}"
        except Exception as e:
            return f"Error storing finding: {e}"
        
    def get_all_findings(self, agent_name: Optional[str] = None) -> str:
        """
        Retrieve all findings for a specific agent or all agents.
        If agent_name is provided, returns findings from {agent_name}.json
        If agent_name is None, returns findings from all agent files.
        """
        try:
            if agent_name:
                agent_file = os.path.join(self.findings_dir, f"{agent_name}.json")
                if not os.path.exists(agent_file):
                    return f"No findings found for {agent_name}"
                
                with open(agent_file, 'r', encoding='utf-8') as f:
                    findings = json.load(f)
                
                return json.dumps({agent_name: findings}, indent=2)
            else:
                # Return all agent findings
                all_findings = {}
                for filename in os.listdir(self.findings_dir):
                    if filename.endswith('.json') and not filename.startswith('final_'):
                        agent_name_from_file = filename.replace('.json', '')
                        agent_file = os.path.join(self.findings_dir, filename)
                        with open(agent_file, 'r', encoding='utf-8') as f:
                            all_findings[agent_name_from_file] = json.load(f)
                
                return json.dumps(all_findings, indent=2)
        except Exception as e:
            return f"Error retrieving findings: {e}"
        
    def run_linter(self) -> str:
        """
        Runs flake8 on the entire project directory, excluding common virtualenv and cache folders.
        Returns aggregated code style and quality issues.
        """
        real_path = self.sandbox_dir
        print(f"[Linter Tool] path: {real_path}")
        if not real_path:
            return "Error: Path not found."

        if not os.path.isdir(real_path):
            return "Error: Linter must be run on a directory, not a single file."

        # Exclude patterns: venv, .venv, __pycache__, site-packages, .git, etc.
        exclude_dirs = [
            "venv", ".venv", "__pycache__", "site-packages", ".git", "env", "node_modules"
        ]
        exclude_arg = "--exclude=" + ",".join(exclude_dirs)

        try:
            result = subprocess.run(
                ['flake8', real_path, exclude_arg],
                capture_output=True,
                text=True,
                check=False
            )

            if result.stdout.strip():
                return f"Linter results for '{real_path}':\n{result.stdout}"
            else:
                return f"No linter issues found in the directory '{real_path}'."
        except FileNotFoundError:
            return "Error: `flake8` is not installed. Run `pip install flake8` to enable the linter tool."
        except Exception as e:
            return f"Error running linter: {e}"

    
    def search_code(self, keyword: str) -> str:
        """Search for a string. Returns 'File: Line: Content'."""
        results = []
        for root, dirs, files in os.walk(self.sandbox_dir, topdown=True):
            # Modify dirs in-place to skip excluded folders
            dirs[:] = [d for d in dirs if d not in self.exclude_dirs]

            for file in files:
                if file.endswith(('.py', '.json', '.md', '.txt', '.yml')):
                    path = os.path.join(root, file)
                    rel = os.path.relpath(path, self.sandbox_dir)
                    try:
                        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                            for i, line in enumerate(f):
                                if keyword in line:
                                    results.append(f"{rel}: L{i+1}: {line.strip()}")
                    except: pass
        return "\n".join(results) or "No matches found."

   

    def to_tool_list(self) -> List[FunctionTool]:
        return [
            FunctionTool.from_defaults(fn=self.list_files),
            FunctionTool.from_defaults(fn=self.read_code),
            FunctionTool.from_defaults(fn=self.search_code),
            
            FunctionTool.from_defaults(fn=self.get_codebase_metadata),
            FunctionTool.from_defaults(fn=self.store_finding),
            
        ]