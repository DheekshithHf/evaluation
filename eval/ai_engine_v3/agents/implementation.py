import os
import traceback 
from typing import List
from llama_index.core.agent.workflow import FunctionAgent

from llama_index.core import Settings
from llama_index.llms.bedrock_converse import BedrockConverse
import logging
import json
import logging
from llama_index.core import set_global_handler

import logging
logger = logging.getLogger(__name__)


# Enable LlamaIndex logging
logging.getLogger("llama_index").setLevel(logging.DEBUG)
set_global_handler("simple")


 # <--- CHANGED
from .utils.code_locator import CodeLocator
from .utils.formatting import load_prompt
from ..tools import FileSystemTools  # <--- CHANGED
from ..constants import SANDBOX_DIR, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION_NAME



class ImplementationAgent:

    def __init__(self):
        
        self.llm = BedrockConverse(
            model="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
            region_name=AWS_REGION_NAME,
            max_tokens=10000,  
            temperature=0.1
        )
        Settings.llm = self.llm
        
    async def run(self, file_paths: List[str], repo_name: str, global_rules: str = "", assignment_context: str = "") -> dict:
        logger.info("[ImplementationAgent] Starting Review...")
        

        if not file_paths:
            logger.warning("[ImplementationAgent] No files assigned.")
            return {"error": "No files assigned."}
        
        # 1. Setup Tools
        try:
            file_hints = "\n".join(file_paths)
            sandbox_dir = os.path.join(SANDBOX_DIR, repo_name)
            fs_tools_instance = FileSystemTools(sandbox_dir)

            # Initialize Tools with sandbox_dir
            fs_tools = fs_tools_instance.to_tool_list()

            # Get the findings directory path for later retrieval
            findings_dir = os.path.join(os.path.dirname(sandbox_dir), '.agent_findings')
            implementation_findings_file = os.path.join(findings_dir, 'implementation.json')
             
            # FILE I/O SAFETY: Check permissions before trying to delete
            if os.path.exists(implementation_findings_file):
                try:
                    os.remove(implementation_findings_file)
                    logger.debug(f"Cleared old findings: {implementation_findings_file}")
                except OSError as e:
                    logger.error(f"Permission denied deleting old findings: {e}")
            
        except Exception as e:
            # Log the stack trace
            logger.exception("Tool/Path Setup Failed")
            return {"error": f"Tool/Path Setup Failed: {str(e)}"}

        # 2. Load Prompt
        try:
            raw_template = load_prompt("implementation.md")
            system_prompt = raw_template.format(
                rules_block=global_rules if global_rules else "Standard Best Practices",
                        assingment_context=assignment_context if assignment_context else "No specific assignment context provided"

            )
        except Exception as e:
            return {"error": f"Prompt Error: {e}"}

        # 3. Initialize FunctionAgent
        agent = FunctionAgent(
            name="ImplementationAgent",
            description="Reviews functional correctness and verifies that code solves the problem as described in assignment context",
            system_prompt=system_prompt,
            tools=fs_tools,
            llm=self.llm,
            verbose=True,
            max_iterations = 15
            # output_cls=DetailedReview 
        )

        # 4. Execute
        try:
            
            task_msg = (
    "Audit the Business Logic. Read from these given files:\n"
    "<files_to_read>\n"
    f"{file_hints}\n"
    "</files_to_read>\n"
    "You MUST ONLY read and analyze the files listed above in <files_to_read>. "
    "1. Verify that all required features and business rules from given <assignment_context> are present and correctly implemented.\n"
    "2. Group similar logic files together ( 3 files per group). Use `read_code` with a list of 3 file paths per tool call to gain context about all those files collectively. By calling the tool on small, related groups of files, you reduce hallucination and improve the accuracy of your analysis.\n"
    "3. After analyzing each group, immediately use `store_finding('implementation', finding_json)` to save your findings before moving to the next group.\n"
    "4. Process files sequentially: group → read → analyze efficiently (make quick decisions if requirements are clear) → store → next group."    "CRITICAL INSTRUCTIONS:\n"
    "- Read ONLY the files given in the initial file list inside the tag </files_to_read>; do NOT read any other files, as the rest are assigned to different agents\n"
    "- Do NOT make multiple iterative tool calls unless absolutely required.\n"
    "- Use store_finding after EACH group to preserve findings before moving to the next group.\n"
    "- After all findings are stored, simply output 'SUCCESS' and terminate; this reduces token usage by avoiding unnecessary output."

)
            response = await agent.run(user_msg=task_msg, max_iterations=30)
            reviewed_files = fs_tools_instance.get_read_files()
        except ValueError as e:
            # LlamaIndex throws ValueError if context window is exceeded
            logger.error(f"Context Window Exceeded or Value Error: {e}")
            return {"error": "Context limit reached. Reduce batch size."}
        except Exception as e:
            traceback.print_exc()
            # Capture CRASHES in the LLM communication
            logger.exception("Agent execution crashed (LLM or Network)")
            return {"error": f"Agent execution crashed: {str(e)}"}
       

        try:
            if not os.path.exists(implementation_findings_file):
                logger.warning(f"Findings file missing: {implementation_findings_file}")
                return {
                    "agent_name": "ImplementationAgent",
                    "detailed_findings": [],
                    "warning": "Agent completed but no findings were stored."
                }
            
            with open(implementation_findings_file, 'r', encoding='utf-8') as f:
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
            
        except json.JSONDecodeError as e:
            # This happens if the Agent writes "Starting JSON..." [crash] (incomplete file)
            logger.error(f"Corrupted JSON in findings file: {e}")
            return {"error": "Agent generated corrupted JSON findings."}
        except IOError as e:
            logger.error(f"Disk read error: {e}")
            return {"error": "Failed to read agent output from disk."}

        # 6. Post-Processing: Add code snippets using CodeLocator
        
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
                # Log specific bad finding but continue with the others
                logger.warning(f"Skipping malformed finding in post-process: {finding.get('file_name')} - {e}")

        # 7. Save enriched findings BACK to the original JSON file (replacing enriched file logic)
        try:
            with open(implementation_findings_file, 'w', encoding='utf-8') as f:
                json.dump(findings_list, f, indent=2)
            print(f"[ImplementationAgent] Updated {implementation_findings_file} with code snippets")
        except Exception as e:
            print(f"[ImplementationAgent] Warning: Could not update findings file: {e}")
        
        ## FOR DEBUGGING: 
        # 8. Save reviewed_files to a txt file
        try:
            reviewed_files_txt = os.path.join(findings_dir, 'implementation_reviewed_files.txt')
            with open(reviewed_files_txt, 'w', encoding='utf-8') as f:
                f.write(f"Files reviewed by ImplementationAgent:\n")
                f.write(f"Total: {len(reviewed_files)}\n")
                f.write("-" * 60 + "\n")
                for file_path in reviewed_files:
                    f.write(f"{file_path}\n")
            print(f"[ImplementationAgent] Saved reviewed files list to {reviewed_files_txt}")
        except Exception as e:
            print(f"[ImplementationAgent] Warning: Could not save reviewed files list: {e}")

        # 9. Return in the same format as before - with agent_name and detailed_findings
        review_dict = {
            "agent_name": "ImplementationAgent",
            "detailed_findings": findings_list,
            "reviewed_files": reviewed_files
        }
        
        print(f"[ImplementationAgent] Returning {len(findings_list)} findings to main.")
        return review_dict