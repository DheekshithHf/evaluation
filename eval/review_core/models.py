# review_core/models.py
from django.db import models



# class RoleDefinition(models.Model):
#     """Store role evaluation criteria (global_rules)"""
#     name = models.CharField(max_length=100, unique=True)  # e.g., 'senior', 'intern', 'junior_frontend'
#     display_name = models.CharField(max_length=200)  # e.g., 'Senior Developer'
#     content = models.TextField()  # The actual rules/criteria
#     is_active = models.BooleanField(default=True)
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
    
#     class Meta:
#         ordering = ['name']
    
#     def __str__(self):
#         return self.display_name


# class AssignmentDefinition(models.Model):
#     """Store assignment contexts"""
#     name = models.CharField(max_length=100, unique=True)  # e.g., 'gmail', 'chartify'
#     display_name = models.CharField(max_length=200)  # e.g., 'Gmail Clone Assignment'
#     content = models.TextField()  # The assignment description/context
#     is_active = models.BooleanField(default=True)
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)
    
#     class Meta:
#         ordering = ['name']
    
#     def __str__(self):
#         return self.display_name



class ReviewRequest(models.Model):
    # Inputs
    repo_url = models.URLField()
    role = models.CharField(
        max_length=50,
        choices=[
            ('senior', 'Senior Developer'),
            ('intern', 'Intern')
        ],
        default='senior'
    )
    
    # Outputs
    score = models.IntegerField(default=0)  # Extracted for quick access
    report_content = models.JSONField(blank=True, null=True)  # Complete result from reporter
    
    # Status tracking
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('processing', 'Processing'),
            ('completed', 'Completed'),
            ('failed', 'Failed')
        ],
        default='pending'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.repo_url} - {self.score}"
    
    def get_api_response(self):
        """
        Format response for frontend API.
        Converts error_line_numbers to highlighted_lines.
        """
        if not self.report_content:
            return {
                'status': self.status,
                'candidate_score': self.score,
                'verdict': 'PENDING',
                'overall_summary': '',
                'rule_compliance_decision': '',
                'key_takeaways': '',
                'detailed_findings': []
            }
        
        # Create response from report_content
        response = {
            'status': self.status,
            'repo_url': self.repo_url,  # Include repo_url for frontend
            'candidate_score': self.report_content.get('candidate_score', self.score),
            'verdict': self.report_content.get('verdict', 'PENDING'),
            'overall_summary': self.report_content.get('overall_summary', ''),
            'rule_compliance_decision': self.report_content.get('rule_compliance_decision', ''),
            'key_takeaways': self.report_content.get('key_takeaways', ''),
            'detailed_findings': []
        }
        
        # Convert error_line_numbers to highlighted_lines for frontend
        if 'detailed_findings' in self.report_content:
            findings = self.report_content['detailed_findings']
            for finding in findings:
                finding_copy = dict(finding)
                if 'error_line_numbers' in finding_copy:
                    finding_copy['highlighted_lines'] = finding_copy.pop('error_line_numbers')
                response['detailed_findings'].append(finding_copy)
        
        return response