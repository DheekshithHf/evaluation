from typing import List, Literal
from pydantic import BaseModel, Field


class SingleDecision(BaseModel):
    """Data model for a single file's routing decision."""
    file_path: str = Field(description="The exact path of the file being routed.")
    agent_name: Literal[
        "ImplementationAgent", 
        "MaintainabilityAgent"
    ] = Field(description="The chosen agent for the file, based on its conceptual purpose.")
    reasoning: str = Field(description="A brief, clear reason for the choice based on the file's content and purpose.")

class BatchAgentDecisions(BaseModel):
    """The final JSON object containing a list of all routing decisions."""
    decisions: List[SingleDecision] = Field(description="The complete list of routing decisions for all files.")


class ReporterReviewFinding(BaseModel):
    
    category: Literal["STRENGTH", "WEAKNESS", "SECURITY_RISK", "SUGGESTION"] = Field(
        description="Type of finding."
    )
    statement: str = Field(
        description="The technical explanation of the issue."
    )
    file_name: str = Field(
        description="The relative file path (e.g. 'src/db.py')."
    )
  
    line_start: int = Field(
        description="The starting line number (integer) of the code block."
    )
    line_end: int = Field(
        description="The ending line number (integer) of the code block."
    )
  
    suggestion: str = Field(
        description="Actionable advice with a code example fix."
    )
    error_line_numbers: List[int] = Field(
        description="The specific line numbers within the code block where the error/problem occurs."
    )
    

class FinalEvaluationStructure(BaseModel):
    candidate_score: int = Field(description="Score 0-100.")
    verdict: str = Field(description="Final decision (e.g., STRONG_HIRE, HIRE, LEAN_HIRE, NO_HIRE).")
    overall_summary: str = Field(description="A summary of the user's skills, covering both strengths and weaknesses found in the assignment.")
    rule_compliance_decision: str = Field(description="A combined justification of the Verdict based strictly on the Global Rules.")
    key_takeaways: str = Field(description="A final summary list of both good and bad things done by the user.")
    detailed_findings: list[ReporterReviewFinding] = Field(description="List of findings with code context.")


