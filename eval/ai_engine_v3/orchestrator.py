import os
import json
from typing import List, Dict, Any

from llama_index.core.agent import FunctionAgent

from llama_index.core import Settings
from llama_index.llms.bedrock_converse import BedrockConverse
import re

import logging
logger = logging.getLogger(__name__)

from .tools import FileSystemTools
from .agents.utils.formatting import load_prompt
from .schema import BatchAgentDecisions 

from .constants import SANDBOX_DIR, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION_NAME


# --- The Agentic Orchestrator Class ---

class BatchOrchestratorAgent:
    """
    An agentic orchestrator that uses tools to analyze a codebase and route
    files to specialized agents for review.
    """
    def __init__(self ):
        print("[Orchestrator] Initializing Agentic Orchestrator...")
        self.sandbox_dir = SANDBOX_DIR
        self.llm = BedrockConverse(
            model="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
            region_name=AWS_REGION_NAME,
            max_tokens=8192,  
            temperature=0.1
        )
        Settings.llm = self.llm
        self.LARGE_CODEBASE_THRESHOLD_LINES = 2000

    async def create_tasks(self, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Analyzes the codebase metadata and routes files to the appropriate agents.
        """
        file_paths = [f.get("file_path") for f in metadata.get("files", []) if f.get("file_path")]
        file_list_str = "\n".join(file_paths)
        if not file_paths:
            print("[Orchestrator] No files provided to route.")
            return []
        
        logger.info(f"[Orchestrator] Received {len(file_paths)} files to route.")
        repo_name = metadata.get("repo_name", "repo")
        # --- 1. Setup Tools ---
        sandbox_dir_tool = os.path.join(self.sandbox_dir, repo_name)
        all_tools = FileSystemTools(sandbox_dir_tool).to_tool_list()

        # --- 2. Load Prompt from Markdown ---
        try:
            system_prompt = load_prompt("orchestrator.md")
        except Exception as e:
            logger.error(f"[Orchestrator] CRITICAL ERROR: Failed to load orchestrator.md prompt: {e}")
            return [{"error": f"Failed to load orchestrator prompt: {e}"}]

       
        # NEED TO REMOVE THE PRINT #
        
        # --- 3. Prepare Context and Task Message for the Agent ---
        print("=== File List ===")
        print(file_list_str)
        print("=== Codebase Metadata (Summary) ===")
        print("Repo Name:", metadata.get("repo_name"))
        print("Total Lines:", metadata.get("total_lines"))
        print("First 5 Files:")
        for f in metadata.get("files", [])[:5]:
            print("  -", f.get("file_path"))
        
        # NEED TO REMOVE THE PRINT #

        task_msg = (
            "### File List\n"
            f"{file_list_str}\n"
            "### Codebase Metadata\n"
            f"{json.dumps(metadata, indent=2)}\n"
            "You are NOT given any file content. Use your available tools (such as `read_code`) to inspect any files whose purpose is not clear from the name or metadata."
            "It is critical that you do not miss any file—assign every relevant file and folder accurately to the appropriate agent based on its purpose.\n"
            "Do not guess file contents or structure—always use the tools to fetch real data as needed.\n"
            "Never include empty files in your output; only assign files with meaningful content that contribute to evaluating the candidate's work and approach for both agents.\n`"
            "Keep the 'reasoning' field VERY BRIEF (max 10 words) to ensure the JSON output fits within the token limit.\n"
            "Your JSON output must always be fully closed and complete. Do NOT leave the output half-finished, with missing brackets, or incomplete lists. Always ensure the JSON object is properly closed at the end."
        )

        # --- 4. Initialize and Run Agent ---
        agent = FunctionAgent(
            name="OrchestratorAgent",
            description="Routes code files to specialized agents based on their purpose.",
            llm=self.llm,
            system_prompt=system_prompt,
            tools=all_tools,
            max_iterations = 5 ,
            output_cls=BatchAgentDecisions,
            verbose=True
        )
        
        try:
            response = await agent.run(user_msg=task_msg)
            logger.info("[Orchestrator] Agentic routing completed.")
            
            # Handle both structured and string responses
            structured_data = getattr(response, 'structured_response', None)
            
            # Fallback for parsing
            if structured_data is None:
                logger.error("[Orchestrator] No structured response received.")
                return []
            
            # If it's already a BatchAgentDecisions object
            if hasattr(structured_data, 'decisions'):
                decisions = [
                    d.model_dump() if hasattr(d, "model_dump") else d 
                    for d in structured_data.decisions
                ]
            # If it's a dict
            elif isinstance(structured_data, dict):
                decisions = structured_data.get('decisions', [])
            # If it's a string (Claude sometimes returns text)
            elif isinstance(structured_data, str):
                logger.info("[Orchestrator] WARNING: Received string response, attempting to parse JSON...")
                
                # Try to extract JSON from the string
                json_match = re.search(r'\{[\s\S]*"decisions"[\s\S]*\}', structured_data)
                if json_match:
                    decisions_data = json.loads(json_match.group())
                    decisions = decisions_data.get('decisions', [])
                else:
                    logger.error("[Orchestrator] ERROR: Could not parse JSON from string response.")
                    decisions = []
            else:
                logger.error(f"[Orchestrator] ERROR: Unexpected response type: {type(structured_data)}")
                decisions = []
            
            return decisions
        except json.JSONDecodeError:
            # CRITICAL: Log the raw text so you can debug WHY it failed
            logger.error(f"[Orchestrator] JSON Parse Failed. Raw output: {getattr(response, 'response', 'Unknown')}")
            return []
            
        except Exception as e:
            logger.exception("[Orchestrator] Critical Routing Failure")
            # Fallback: Assign everything to one agent so pipeline doesn't stop
            logger.info("Applying fallback: Assigning all files to ImplementationAgent")
            return [{
                "file_path": path,
                "agent_name": "ImplementationAgent",
                "reasoning": "Fallback due to orchestrator crash"
            } for path in file_paths]
