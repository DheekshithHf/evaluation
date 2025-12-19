import os
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict

from llama_index.core.workflow import (
    Workflow,
    StartEvent,
    StopEvent,
    step,
    Context,
    Event
)

# Import agents
from .indexer import IndexerAgent
from .orchestrator import BatchOrchestratorAgent
from .agents.implementation import ImplementationAgent
from .agents.maintainability import MaintainabilityAgent
from .agents.reporter import ReporterAgent

from dotenv import load_dotenv
load_dotenv()

from .constants import SANDBOX_DIR


# ===== WORKFLOW EVENTS =====

class IndexingCompleteEvent(Event):
    """Emitted after repository indexing"""
    repo_metadata: Dict[str, Any]
    repo_name: str
    local_path: str


class TasksCreatedEvent(Event):
    """Emitted after orchestrator creates task assignments"""
    tasks: List[Dict[str, Any]]
    repo_metadata: Dict[str, Any]
    repo_name: str


class AgentTaskEvent(Event):
    """Sent to individual agents"""
    agent_name: str
    file_paths: List[str]
    repo_name: str
    reviewed_files: Optional[List[str]] = None  # For MaintainabilityAgent


class AgentCompleteEvent(Event):
    """Emitted when an agent finishes"""
    agent_name: str
    result: Dict[str, Any]
    reviewed_files: Optional[List[str]] = None  # From ImplementationAgent


class AllAgentsCompleteEvent(Event):
    """Emitted when all specialist agents are done"""
    findings: List[Dict[str, Any]]
    repo_metadata: Dict[str, Any]


# ===== MAIN WORKFLOW =====

class CodeReviewWorkflow(Workflow):
    """
    Event-driven code review workflow with proper state management.
    """
    
    def __init__(
        self, 
        global_rules: str,
        assignment_context: str = "",
        timeout: int = 1800,
        verbose: bool = True
    ):
        super().__init__(timeout=timeout, verbose=verbose)
        
        self.global_rules = global_rules
        self.assignment_context = assignment_context
        
        # Concurrency control for API rate limits
        self.agent_semaphore = asyncio.Semaphore(1)  # Sequential execution


    @step
    async def index_repository(self, ctx: Context, ev: StartEvent) -> IndexingCompleteEvent:
        """
        Step 1: Clone and index the repository
        """
        print("\n" + "="*80)
        print("📦 [STEP 1/4] INDEXING REPOSITORY")
        print("="*80)
        
        repo_url = ev.repo_url
        
        try:
            print("SANDBOX DIRECTORY:")
            print(SANDBOX_DIR)  
            indexer = IndexerAgent(sandbox_dir=SANDBOX_DIR)
            
            local_path = indexer.clone_repo(repo_url)
            repo_metadata = indexer.index_repo(local_path)
            repo_name = repo_metadata.get("repo_name", "unknown_repo")
            
            print(f"✅ Indexed {len(repo_metadata['files'])} files")
            print(f"   Repository: {repo_name}")
            print(f"   Total Lines: {repo_metadata.get('total_lines', 0)}")
            
            # Store in context for later steps (correct API: ctx.store.set)
            await ctx.store.set("repo_metadata", repo_metadata)
            await ctx.store.set("repo_name", repo_name)
            
            return IndexingCompleteEvent(
                repo_metadata=repo_metadata,
                repo_name=repo_name,
                local_path=local_path
            )
            
        except FileNotFoundError as e:
            print(f"❌ Indexing failed: Repository not found - {e}")
            raise
        except ValueError as e:
            print(f"❌ Indexing failed: Invalid repository data - {e}")
            raise
        except OSError as e:
            print(f"❌ Indexing failed: File system error - {e}")
            raise


    @step
    async def create_tasks(self, ctx: Context, ev: IndexingCompleteEvent) -> TasksCreatedEvent:
        """
        Step 2: Orchestrate task assignments
        """
        print("\n" + "="*80)
        print("🎯 [STEP 2/4] ORCHESTRATING TASKS")
        print("="*80)
        
        try:
            orchestrator = BatchOrchestratorAgent()
            tasks = await orchestrator.create_tasks(ev.repo_metadata)
            
            
            # Store for aggregation tracking (correct API: ctx.store.set)
            await ctx.store.set("total_agents", 2)  # Implementation + Maintainability
            await ctx.store.set("completed_agents", 0)
            
            return TasksCreatedEvent(
                tasks=tasks,
                repo_metadata=ev.repo_metadata,
                repo_name=ev.repo_name
            )
            
        except AttributeError as e:
            print(f"❌ Orchestration failed: Invalid metadata structure - {e}")
            raise
        except KeyError as e:
            print(f"❌ Orchestration failed: Missing required metadata key - {e}")
            raise


    @step
    async def dispatch_agents(self, ctx: Context, ev: TasksCreatedEvent) -> AgentTaskEvent:
        """
        Step 3a: Group tasks by agent and dispatch
        """
        print("\n" + "="*80)
        print("🚀 [STEP 3/4] DISPATCHING SPECIALIST AGENTS")
        print("="*80)
        
        # Group files by agent
        agent_tasks = defaultdict(list)
        for task in ev.tasks:
            agent_tasks[task['agent_name']].append(task['file_path'])
        
        # Initialize results collection (correct API: ctx.store.set)
        await ctx.store.set("agent_results", [])
        await ctx.store.set("reviewed_files_impl", [])
        
        # Dispatch ImplementationAgent FIRST (others depend on it)
        if "ImplementationAgent" in agent_tasks:
            impl_files = agent_tasks["ImplementationAgent"]
            print(f"\n⚡ Dispatching ImplementationAgent ({len(impl_files)} files)")
            
            ctx.send_event(AgentTaskEvent(
                agent_name="ImplementationAgent",
                file_paths=impl_files,
                repo_name=ev.repo_name,
                reviewed_files=None
            ))
        
        # Dispatch MaintainabilityAgent (will wait for ImplementationAgent)
        if "MaintainabilityAgent" in agent_tasks:
            maint_files = agent_tasks["MaintainabilityAgent"]
            print(f"⚡ Dispatching MaintainabilityAgent ({len(maint_files)} files)")
            
            ctx.send_event(AgentTaskEvent(
                agent_name="MaintainabilityAgent",
                file_paths=maint_files,
                repo_name=ev.repo_name,
                reviewed_files=None  # Will be set after ImplementationAgent completes
            ))
        
        return None  # No direct event emission, agents will emit when done


    @step
    async def run_agent(self, ctx: Context, ev: AgentTaskEvent) -> AgentCompleteEvent:
        """
        Step 3b: Execute individual agent with concurrency control
        """
        agent_name = ev.agent_name
        
        # Wait for semaphore (ensures sequential execution)
        async with self.agent_semaphore:
            
            try:
                # Initialize agent and run based on agent type
                if agent_name == "ImplementationAgent":
                    agent = ImplementationAgent()
                    result = await agent.run(
                        file_paths=ev.file_paths,
                        repo_name=ev.repo_name,
                        global_rules=self.global_rules,
                        assignment_context=self.assignment_context
                    )
                    
                    # Extract and store reviewed files for MaintainabilityAgent (correct API: ctx.store.set)
                    reviewed_files_list = result.get("reviewed_files", [])
                    await ctx.store.set("reviewed_files_impl", reviewed_files_list)
                    
                elif agent_name == "MaintainabilityAgent":
                    # Get reviewed files from ImplementationAgent (correct API: ctx.store.get)
                    reviewed_files = await ctx.store.get("reviewed_files_impl", default=[])
                    print(f"   Skipping {len(reviewed_files)} files reviewed by ImplementationAgent")
                    
                    agent = MaintainabilityAgent()
                    result = await agent.run(
                        file_paths=ev.file_paths,
                        repo_name=ev.repo_name,
                        reviewed_files=reviewed_files,
                        global_rules=self.global_rules,
                        assignment_context=self.assignment_context
                    )
                    reviewed_files_list = []  # MaintainabilityAgent doesn't return reviewed_files
                else:
                    raise ValueError(f"Unknown agent: {agent_name}")
                
                # Ensure agent_name is in result
                if isinstance(result, dict):
                    result["agent_name"] = agent_name
                
                print(f"✅ [{agent_name}] Completed successfully")
                
                # Rate limiting cooldown
                print(f"⏳ [{agent_name}] Cooldown period (10s)...")
                
                
                return AgentCompleteEvent(
                    agent_name=agent_name,
                    result=result,
                    reviewed_files=reviewed_files_list if agent_name == "ImplementationAgent" else None
                )
                
            except ValueError as e:
                print(f"❌ [{agent_name}] Configuration error: {e}")
                return AgentCompleteEvent(
                    agent_name=agent_name,
                    result={
                        "agent_name": agent_name,
                        "error": f"Configuration error: {str(e)}",
                        "detailed_findings": []
                    }
                )
            except KeyError as e:
                print(f"❌ [{agent_name}] Missing required data: {e}")
                return AgentCompleteEvent(
                    agent_name=agent_name,
                    result={
                        "agent_name": agent_name,
                        "error": f"Missing required data: {str(e)}",
                        "detailed_findings": []
                    }
                )
            except asyncio.TimeoutError:
                print(f"❌ [{agent_name}] Execution timeout")
                return AgentCompleteEvent(
                    agent_name=agent_name,
                    result={
                        "agent_name": agent_name,
                        "error": "Agent execution timeout",
                        "detailed_findings": []
                    }
                )


    @step
    async def aggregate_results(
        self, 
        ctx: Context, 
        ev: AgentCompleteEvent
    ) -> Optional[AllAgentsCompleteEvent]:
        """
        Step 3c: Collect agent results and check if all are done
        """
        results = await ctx.store.get("agent_results", default=[])
        results.append(ev.result)
        await ctx.store.set("agent_results", results)
        
        # Update counter
        completed = await ctx.store.get("completed_agents", default=0)
        completed += 1
        await ctx.store.set("completed_agents", completed)
        
        total = await ctx.store.get("total_agents", default=2)
        
        print(f"\n📊 Progress: {completed}/{total} agents completed")
        
        # Check if all done
        if completed >= total:
            repo_metadata = await ctx.store.get("repo_metadata")
            
            print("\n✅ All specialist agents completed!")
            
            return AllAgentsCompleteEvent(
                findings=results,
                repo_metadata=repo_metadata
            )
        
        return None  # Keep waiting


    @step
    async def generate_report(
        self, 
        ctx: Context, 
        ev: AllAgentsCompleteEvent
    ) -> StopEvent:
        """
        Step 4: Generate final evaluation report
        """
        print("\n" + "="*80)
        print("📝 [STEP 4/4] GENERATING FINAL REPORT")
        print("="*80)
        
        try:
            reporter = ReporterAgent()
            
            # Get all file paths for context
            all_files = []
            for finding in ev.findings:
                if "reviewed_files" in finding:
                    all_files.extend(finding["reviewed_files"])
            
            result = await reporter.run(
                file_paths=all_files,
                repo_metadata=ev.repo_metadata,
                global_rules=self.global_rules,
                assignment_context=self.assignment_context,
                agent_findings=ev.findings
            )
            
            print("\n✅ REPORT GENERATION COMPLETE!")
            print(f"   Score: {result.get('candidate_score', 0)}/100")
            print(f"   Verdict: {result.get('verdict', 'UNKNOWN')}")
            print("="*80 + "\n")
            
            return StopEvent(result=result)
            
        except ImportError as e:
            print(f"❌ Report generation failed: Missing module - {e}")
            return StopEvent(result={
                "error": f"Missing required module: {str(e)}",
                "candidate_score": 0,
                "verdict": "ERROR",
                "overall_summary": f"Failed to generate report due to missing module: {str(e)}",
                "detailed_findings": []
            })
        except ValueError as e:
            print(f"❌ Report generation failed: Invalid data - {e}")
            return StopEvent(result={
                "error": f"Invalid data format: {str(e)}",
                "candidate_score": 0,
                "verdict": "ERROR",
                "overall_summary": f"Failed to generate report due to invalid data: {str(e)}",
                "detailed_findings": []
            })
        except KeyError as e:
            print(f"❌ Report generation failed: Missing required field - {e}")
            return StopEvent(result={
                "error": f"Missing required field: {str(e)}",
                "candidate_score": 0,
                "verdict": "ERROR",
                "overall_summary": f"Failed to generate report due to missing field: {str(e)}",
                "detailed_findings": []
            })


# ===== PUBLIC API =====

async def run_code_review_workflow(
    repo_url: str, 
    global_rules: str,
    assignment_context: str = ""
) -> Dict[str, Any]:
    """
    Run the complete code review workflow.
    
    Args:
        repo_url: Git repository URL
        global_rules: Evaluation criteria
        assignment_context: Assignment details
    
    Returns:
        Complete review report from ReporterAgent
    """
    workflow = CodeReviewWorkflow(
        global_rules=global_rules,
        assignment_context=assignment_context,
        timeout=1200,  # 20 minutes
        verbose=True
    )
    
    result = await workflow.run(repo_url=repo_url)
    return result


def run_code_review_sync(
    repo_url: str, 
    global_rules: str,
    assignment_context: str = ""
) -> Dict[str, Any]:
    """
    Synchronous wrapper for Django views.
    
    Args:
        repo_url: Git repository URL
        global_rules: Evaluation criteria
        assignment_context: Assignment details
    
    Returns:
        Complete review report from ReporterAgent
    """
    return asyncio.run(
        run_code_review_workflow(repo_url, global_rules, assignment_context)
    )
