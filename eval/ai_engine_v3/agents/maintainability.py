import os
import traceback
from typing import List
from llama_index.core.agent.workflow import FunctionAgent

from llama_index.core import Settings
import json 

from .utils.code_locator import CodeLocator
from .utils.formatting import load_prompt
from ..tools import FileSystemTools  
from llama_index.llms.bedrock_converse import BedrockConverse
from ..constants import SANDBOX_DIR, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION_NAME




class MaintainabilityAgent:
    def __init__(self):
        # Using Gemini 1.5 Flash (Stable)
        self.llm = BedrockConverse(
            model="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
            region_name=AWS_REGION_NAME,
            max_tokens=8192,  
            temperature=0.1
        )
        Settings.llm = self.llm


    async def run(self, file_paths: List[str], repo_name: str,reviewed_files: List[str] = None, global_rules: str = "", assignment_context: str = "") -> dict:
        print("[MaintainabilityAgent] Starting Maintainability Review...")

        if not file_paths: return {"error": "No files assigned."}
        
        # 1. Setup Tools
        try:
            
            # Get the repo root (absolute path)
            file_hints = "\n".join(file_paths)
            sandbox_dir = os.path.join(SANDBOX_DIR, repo_name)
            
            fs_tools_instance = FileSystemTools(sandbox_dir)
            fs_tools = fs_tools_instance.to_tool_list()
            # Get the findings directory path for later retrieval
            findings_dir = os.path.join(os.path.dirname(sandbox_dir), '.agent_findings')
            maintainability_findings_file = os.path.join(findings_dir, 'maintainability.json')
            
            # CLEAR old findings from previous evaluations
            if os.path.exists(maintainability_findings_file):
                os.remove(maintainability_findings_file)
                print(f"[MaintainabilityAgent] Cleared old findings from {maintainability_findings_file}")
            
        except Exception as e:
            return {"error": f"Tool Setup Failed: {e}"}

        # 2. Load Prompt
        try:
            reviewed_files_str = "\n".join(reviewed_files) if reviewed_files else "None"
            raw_template = load_prompt("maintainability.md")
            system_prompt = raw_template.format(
                rules_block=global_rules if global_rules else "Standard Security & Quality Standards",
                assignment_context=assignment_context if assignment_context else "No specific assignment context provided",
                reviewed_files_block=reviewed_files_str if reviewed_files else "No files have been reviewed yet."
    
            )
        except Exception as e:
            return {"error": f"Prompt Error: {e}"}

        # 3. Initialize FunctionAgent
        agent = FunctionAgent(
            name="MaintainabilityAgent",
            description="Reviews maintainability, security, testing, documentation, and non-functional quality",
            system_prompt=system_prompt,
            tools=fs_tools,
            llm=self.llm,
            verbose=True,
            max_iterations = 15
            
        )

        # 4. Execute
        try:
                               
            task_msg = (
    f"Review the maintainability, security, and non-functional quality of the code based on <assignment_context> and <global_rules>.\n"
    " Read from these given files:\n"
    "<files_to_read>\n"
    f"{file_hints}\n"
    "</files_to_read>\n"
    "You MUST ONLY read and analyze the files listed above in <files_to_read>. "
    "1. Focus on maintainability (code hygiene, modularity, clarity), security (secrets, vulnerabilities, configuration), testing (test presence and quality), and documentation (README, repository health).\n"
    "2. Read only the files given in the initial file list; do NOT read any additional files.\n"
    "3. Group similar files together (3 files per group). Use `read_code` with a list of file paths per tool call to gain context collectively.\n"
    "4. After analyzing each group, immediately use `store_finding('maintainability', finding_json)` to save your findings before moving to the next group.\n"
    "5. Process files sequentially: group → read → analyze → store → next group.\n"
    "CRITICAL INSTRUCTIONS:\n"
    "- Do **NOT** read or analyze any file listed inside ' <already_reviewed_files> ' tag above ; skip all such files completely.\n"
    "- Focus ONLY on maintainability, security, testing, documentation, and repository health.\n"
    "- Focus on SPECIFIC lines where issues occur (15-25 line ranges maximum).\n"
    "- Do NOT make multiple iterative tool calls unless absolutely required.\n"
    "- Use `store_finding('maintainability', finding_json)` after EACH group.\n"
    "- After all findings are stored, simply output 'SUCCESS' and terminate; this reduces token usage by avoiding unnecessary output."

)
                        
            
            response = await agent.run(user_msg=task_msg, max_iterations=30)
            
        except Exception as e:
            traceback.print_exc()
            return {"error": f"Agent execution crashed: {str(e)}"}
        
        try:
            if not os.path.exists(maintainability_findings_file):
                print(f"[MaintainabilityAgent] WARNING: No findings file created at {maintainability_findings_file}")
                return {
                    "agent_name": "MaintainabilityAgent",
                    "detailed_findings": [],
                    "warning": "Agent completed but no findings were stored."
                }
            
            with open(maintainability_findings_file, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)

            # Flatten the nested structure
            findings_list = []
            if isinstance(raw_data, list):
                for item in raw_data:
                    if isinstance(item, dict) and 'detailed_findings' in item:
                        findings_list.extend(item['detailed_findings'])
                    elif isinstance(item, dict):
                        # It's already a flat finding
                        findings_list.append(item)
            else:
                findings_list = []
            
            print(f"[MaintainabilityAgent] Loaded {len(findings_list)} findings from JSON file.")
            
        except json.JSONDecodeError as e:
            return {"error": f"Failed to parse findings JSON: {str(e)}"}
        except Exception as e:
            return {"error": f"Failed to read findings from JSON: {str(e)}"}

        # 6. Post-Processing: Add code snippets using CodeLocator
        print("[MaintainabilityAgent] Post-processing: Extracting code snippets using CodeLocator...")
        
        for finding in findings_list:
            try:
                f_name = finding.get('file_name')
                l_start = int(finding.get('line_start', 0))
                l_end = int(finding.get('line_end', 0))

                if f_name and l_start > 0 and l_end > 0:
                    full_path = os.path.join(sandbox_dir, f_name)
                    
                    if os.path.isdir(full_path): 
                        continue
                    loc_data = CodeLocator.extract_by_line_numbers(
                        file_path=full_path, 
                        start_line=l_start, 
                        end_line=l_end,
                        context_lines=2
                    )
                    
                    # Inject the real code from disk into the finding
                    finding['code_snippet'] = loc_data['code']
                    finding['line_numbers'] = loc_data['line_numbers']
                    finding['line_start'] = loc_data['line_start']
                    finding['line_end'] = loc_data['line_end']
                else:
                    # Fallback: try fuzzy matching if snippet exists
                    current_snippet = finding.get('code_snippet', '')
                    if current_snippet and f_name:
                        full_path = os.path.join(sandbox_dir, f_name)
                        loc_data = CodeLocator.extract_rich_snippet(full_path, current_snippet)
                        finding['line_numbers'] = loc_data['line_numbers']
                        if loc_data['line_numbers'] != "Unknown":
                            finding['code_snippet'] = loc_data['code']
                    else:
                        finding['code_snippet'] = "Code location not specified by Agent."
                        finding['line_numbers'] = "Unknown"
                        
            except Exception as e:
                print(f"[MaintainabilityAgent] Locator Error on {finding.get('file_name')}: {e}")

        
        ## FOR DEBUGGING:
        # 7. Save enriched findings BACK to the original JSON file (replacing enriched file logic)
        try:
            with open(maintainability_findings_file, 'w', encoding='utf-8') as f:
                json.dump(findings_list, f, indent=2)
            print(f"[MaintainabilityAgent] Updated {maintainability_findings_file} with code snippets")
        except Exception as e:
            print(f"[MaintainabilityAgent] Warning: Could not update findings file: {e}")
       
        # 8. Save reviewed_files to a txt file (get from fs_tools_instance)
        try:
            reviewed_files = fs_tools_instance.get_read_files()
            reviewed_files_txt = os.path.join(findings_dir, 'maintainability_reviewed_files.txt')
            with open(reviewed_files_txt, 'w', encoding='utf-8') as f:
                f.write(f"Files reviewed by MaintainabilityAgent:\n")
                f.write(f"Total: {len(reviewed_files)}\n")
                f.write("-" * 60 + "\n")
                for file_path in reviewed_files:
                    f.write(f"{file_path}\n")
            print(f"[MaintainabilityAgent] Saved reviewed files list to {reviewed_files_txt}")
        except Exception as e:
            print(f"[MaintainabilityAgent] Warning: Could not save reviewed files list: {e}")
        
        # 9. Return in the same format as before - with agent_name and detailed_findings
        review_dict = {
            "agent_name": "MaintainabilityAgent",
            "detailed_findings": findings_list
        }
        
        print(f"[MaintainabilityAgent] Returning {len(findings_list)} findings to main.")
        return review_dict



