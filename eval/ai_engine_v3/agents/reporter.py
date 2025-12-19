import os
import traceback
from typing import List, Dict, Any
from llama_index.core.agent.workflow import FunctionAgent

from llama_index.core import Settings

import json
from ..constants import SANDBOX_DIR, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION_NAME



from ..schema import  FinalEvaluationStructure
from pydantic import BaseModel, Field
from .utils.formatting import load_prompt
from .utils.code_locator import CodeLocator
from ..tools import FileSystemTools  
from llama_index.llms.bedrock_converse import BedrockConverse




class ReporterAgent:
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

    async def run(self, file_paths: List[str], repo_metadata: Dict[str, Any] = None ,  global_rules: str = "", agent_findings: List[dict] = None, assignment_context:str = "") -> dict:
        print("[ReporterAgent] Starting Final Report Agentic Workflow...")

        if agent_findings is None:
            agent_findings = []
        
        all_files = repo_metadata.get("all_files", [])
        repository_structure = "\n".join(all_files) if all_files else "No structure information available"

        # 1. Setup Tools
        try:
            repo_name= repo_metadata.get("repo_name", "unknown_repo") 
            sandbox_dir = os.path.join(SANDBOX_DIR, repo_name)
            
            # Initialize Tools with sandbox_dir
            fs_tools = FileSystemTools(sandbox_dir).to_tool_list()
        except Exception as e:
            return {"error": f"Tool Setup Failed: {e}"}

        # 2. Load Prompt
        try:
            raw_template = load_prompt("reporter.md")
            system_prompt = raw_template.format(
                rules_block=global_rules if global_rules else "Standard Evaluation Criteria",
                metadata_context=repo_metadata,
                assignment_context=assignment_context
            )
        except Exception as e:
            return {"error": f"Prompt Error: {e}"}

        # 3. Initialize FunctionAgent
        agent = FunctionAgent(
            name="ReporterAgent",
            description="Synthesizes a human-friendly final report summarizing the candidate's work, strengths, weaknesses, and rule compliance. The report should be clear and actionable for human reviewers.",
            system_prompt=system_prompt,
            tools=fs_tools,
            llm=self.llm,
            verbose=True,
            max_iterations = 5 ,
            output_cls=FinalEvaluationStructure
        )

        # 4. Execute
        try:
            findings_str = json.dumps(agent_findings, indent=2)
            task_msg = (
                f"Here are the findings from the specialist agents:\n\n"
                f"{findings_str}\n\n"
                "--------------------------------------------------\n"
                "INSTRUCTIONS: \n"
                "Write a final evaluation report for the candidate. "
                "Use the findings from other agents and the read_code tool to verify the actual code."
                "The report should be human-friendly and clearly explain what the candidate did.\n\n"
                "REPOSITORY STRUCTURE ANALYSIS:\n"
                f"The repository has the following structure:\n{repository_structure}\n\n"
                "If you notice any bad practices in the repository structure (like missing .gitignore, committed venv/ or node_modules/, missing README/tests/docs, poor organization), mention it briefly in the overall_summary or key_takeaways. Do NOT create separate findings for these.\n\n"

                "CRITICAL INSTRUCTION FOR CODE SNIPPETS:\n"
                "1. Focus on the **SPECIFIC** lines where the error occurs.\n"
                "2. Do NOT select entire functions if they are long.\n"
                "3. Select a MAXIMUM of 20-30 lines that prove the point. If a block is longer, select the most relevant middle section and within that, highlight the specific error lines using the `error_line_numbers` field."
            )
            response = await agent.run(user_msg=task_msg)
            
            # 5. Post-process: Inject code snippets and line numbers using CodeLocator
            raw_response = getattr(response, "structured_response", None)
            if raw_response:
                if hasattr(raw_response, 'model_dump'):
                    review_dict = raw_response.model_dump()
                elif hasattr(raw_response, 'dict'):
                    review_dict = raw_response.dict()
                else:
                    review_dict = raw_response

                # For each finding, inject code and line numbers
                for finding in review_dict.get('detailed_findings', []):
                    try:
                        f_name = finding.get('file_name')
                        l_start = int(finding.get('line_start', 0))
                        l_end = int(finding.get('line_end', 0))
                        if f_name and l_start > 0 and l_end > 0:
                            full_path = os.path.join(sandbox_dir, f_name)
                            
                            if os.path.isdir(full_path):continue

                            loc_data = CodeLocator.extract_by_line_numbers(
                                file_path=full_path,
                                start_line=l_start,
                                end_line=l_end,
                                context_lines=2
                            )
                            finding['code_snippet'] = loc_data['code']
                            finding['line_numbers'] = loc_data['line_numbers']
                            finding['line_start'] = loc_data['line_start']
                            finding['line_end'] = loc_data['line_end']
                        else:
                            finding['code_snippet'] = "Code location not specified by Agent."
                            finding['line_numbers'] = "Unknown"
                            finding['line_start'] = 0
                            finding['line_end'] = 0
                    except Exception as e:
                        finding['code_snippet'] = f"Locator Error: {e}"
                        finding['line_numbers'] = "Error"
                        finding['line_start'] = 0
                        finding['line_end'] = 0

                # Filter out findings that don't have valid code snippets
                valid_findings = []
                for finding in review_dict.get('detailed_findings', []):
                    code = finding.get('code_snippet', '').strip()
                    # Keep only findings that have actual code (not empty, not error messages)
                    if code and code != "Code location not specified by Agent." and not code.startswith("Locator Error:"):
                        valid_findings.append(finding)
                    else:
                        print(f"[ReporterAgent] Filtered out finding without code: {finding.get('file_name', 'Unknown')} - {finding.get('rule_id', 'No rule')}")
                
                # Update with filtered findings
                review_dict['detailed_findings'] = valid_findings
                
                print(f"[ReporterAgent] Filtered findings: {len(review_dict.get('detailed_findings', []))} kept, {len(raw_response.get('detailed_findings', [])) - len(valid_findings)} removed")
                

                return review_dict
            else:
                return {"error": "Agent finished but returned no structured output."}
        except Exception as e:
            traceback.print_exc()
            return {"error": f"Crash: {str(e)}"}