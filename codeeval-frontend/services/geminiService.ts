

// import { FinalReport } from "../types"; 

// // MOCK DATA
// const MOCK_DATA_RAW = {
//   "candidate_score": 75,
//   "verdict": "HIRE",
//   "overall_summary": "The candidate has successfully implemented a standalone Python script...",
//   "rule_compliance_decision": "The candidate has met most of the core requirements...",
//   "key_takeaways": "- Security Vulnerability: The use of eval()...",
//   "detailed_findings": [
//     {
//       "category": "SECURITY_RISK" as const,
//       "statement": "The get_rules method uses eval().",
//       "file_name": "src/database/data_store.py",
//       "line_start": 146,
//       "line_end": 155,
//       "suggestion": "Replace eval() with ast.literal_eval",
//       "code_snippet": "rule_dict['conditions'] = eval(rule_dict['conditions'])",
//       "line_numbers": "L146-155"
//     }
//   ]
// };

// export const generateReview = async (repoUrl: string): Promise<FinalReport> => {
//     const data = MOCK_DATA_RAW;
//     const isHired = data.verdict.toLowerCase().includes('hire') && !data.verdict.toLowerCase().includes('no');
    
//     return {
//       repoUrl: repoUrl || "https://github.com/binaryash/gmail-rulemaster",
//       candidate_score: data.candidate_score,
//       verdict: data.verdict,
//       overall_summary: data.overall_summary,
//       rule_compliance_decision: data.rule_compliance_decision,
//       key_takeaways: data.key_takeaways,
//       detailed_findings: data.detailed_findings,
//       hired: isHired
//     };
// };

import { FinalReport } from "../types";
const API_BASE_URL = 'http://localhost:8000';

// Fetch existing review by ID
export const fetchReviewById = async (reviewId: number): Promise<FinalReport> => {
  try {
    console.log('📥 Fetching review ID:', reviewId);
    
    const response = await fetch(`${API_BASE_URL}/api/review/${reviewId}/`);
    const data = await response.json();
    
    if (data.status === 'completed') {
      const isHired = data.verdict?.toLowerCase().includes('hire') && 
                      !data.verdict?.toLowerCase().includes('no hire');

      return {
        repoUrl: data.repo_url || 'Unknown Repository',
        candidate_score: data.candidate_score,
        verdict: data.verdict,
        overall_summary: data.overall_summary,
        rule_compliance_decision: data.rule_compliance_decision,
        key_takeaways: data.key_takeaways,
        detailed_findings: data.detailed_findings,
        hired: isHired
      };
    } else if (data.status === 'failed') {
      throw new Error(data.error || 'Review failed');
    } else {
      throw new Error('Review is still processing');
    }
  } catch (error) {
    console.error('❌ Error fetching review:', error);
    throw error;
  }
};

// services/geminiService.ts
export const generateReview = async (
  repoUrl: string, 
  assignment: string = 'gmail',
  projectType: string = 'backend',
  role: string = 'senior_backend'
): Promise<FinalReport> => {
  try {
    console.log('📤 Submitting review:', repoUrl, 'Assignment:', assignment, 'Project Type:', projectType, 'Role:', role);
    
    const submitResponse = await fetch(`${API_BASE_URL}/api/review/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        repo_url: repoUrl,
        assignment: assignment,
        project_type: projectType,
        role: role
      })
    });

    const { review_id } = await submitResponse.json();
    console.log('✅ Review ID:', review_id);

    // Poll for completion
    while (true) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      
      const statusResponse = await fetch(`${API_BASE_URL}/api/review/${review_id}/`);
      const data = await statusResponse.json();
      
      console.log('Status:', data.status);
      
      if (data.status === 'completed') {
        const isHired = data.verdict?.toLowerCase().includes('hire') && 
                        !data.verdict?.toLowerCase().includes('no hire');

        return {
          repoUrl,
          candidate_score: data.candidate_score,
          verdict: data.verdict,
          overall_summary: data.overall_summary,
          rule_compliance_decision: data.rule_compliance_decision,
          key_takeaways: data.key_takeaways,
          detailed_findings: data.detailed_findings,
          hired: isHired
        };
      }
      
      if (data.status === 'failed') {
        throw new Error(data.error || 'Review failed');
      }
    }

  } catch (error) {
    console.error('❌ Error:', error);
    throw error;
  }
};

// List all reviews
export const fetchAllReviews = async () => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/reviews/`);
    const data = await response.json();
    return data.reviews || [];
  } catch (error) {
    console.error('❌ Error fetching reviews:', error);
    throw error;
  }
};

// Delete a review
export const deleteReview = async (reviewId: number) => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/review/${reviewId}/delete/`, {
      method: 'DELETE'
    });
    
    if (!response.ok) {
      throw new Error('Failed to delete review');
    }
    
    return await response.json();
  } catch (error) {
    console.error('❌ Error deleting review:', error);
    throw error;
  }
};

// Re-evaluate a review
export const reevaluateReview = async (reviewId: number, assignment: string, projectType: string, role: string) => {
  try {
    const response = await fetch(`${API_BASE_URL}/api/review/${reviewId}/re-evaluate/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        assignment,
        project_type: projectType,
        role
      })
    });
    
    if (!response.ok) {
      throw new Error('Failed to re-evaluate review');
    }
    
    return await response.json();
  } catch (error) {
    console.error('❌ Error re-evaluating review:', error);
    throw error;
  }
};