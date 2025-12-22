# review_core/views.py
import threading
import os
from pathlib import Path
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
import json
import sys

from .models import ReviewRequest

import logging
logger = logging.getLogger(__name__)

# Import workflow-based runner (recommended)
from ai_engine_v3 import run_code_review_sync

def run_analysis_pipeline(review_id, assignment='gmail', project_type='backend', role='senior_backend'):
    """
    Background thread that runs the review.
    Called by api_review view below.
    
    Args:
        review_id: ID of the review request
        assignment: Assignment name (gmail, chartify, etc.)
        project_type: Project type (backend, frontend)
        role: Role name (senior_backend, junior_backend, senior_frontend, junior_frontend)
    """
    print(f"🚀 [Thread] Starting Review #{review_id} - Assignment: {assignment}, Type: {project_type}, Role: {role}")
    
    try:
        review = ReviewRequest.objects.get(id=review_id)
        review.status = 'processing'
        review.save()
        
        current_dir = Path(__file__).parent
        
        # Construct role file path based on role parameter
        rules_file = current_dir / 'config' / 'roles' / f'{role}.md'
        
        # Construct assignment file path based on assignment parameter
        assignment_file = current_dir / 'config' / 'assignment' / f'{assignment}.md'

        if rules_file.exists():
            with open(rules_file, 'r') as f:
                global_rules = f.read()
        else:
            global_rules = "Standard evaluation criteria"
            logger.warning(f"Rules file not found: {rules_file}")

        
        if assignment_file.exists():
            with open(assignment_file, 'r') as f:
                assignment_context = f.read()
        else:
            assignment_context = "No specific assignment context provided"
            logger.warning(f"Assignment file not found: {assignment_file}")
                
        # Run the pipeline - returns complete JSON from reporter
        result = run_code_review_sync(
            repo_url=review.repo_url,
            global_rules=global_rules,
            assignment_context=assignment_context
        )
        
        # Check for errors
        if 'error' in result:
            review.status = 'failed'
            review.report_content = {'error': result['error']}
            review.save()
            print(f"❌ [Thread] Failed: {result['error']}")
            return
        
        logger.info(f"✅ [Thread] Completed Review #{review_id}")
        
        # Store complete result in report_content
        # Extract score separately for quick database queries
        review.score = result.get('candidate_score', 0)
        review.report_content = result  # Store everything else
        review.status = 'completed'
        review.save()
        
        print(f"✅ [Thread] Completed! Score: {review.score}, Verdict: {result.get('verdict')}")
        
    except ReviewRequest.DoesNotExist:
        # SPECIFIC: The ID passed doesn't exist. Don't retry.
        logger.error(f"❌ [Thread] Review ID {review_id} not found in DB.")
        return

    except Exception as e:
        logger.exception(f"❌ [Thread] Critical failure in pipeline for #{review_id}")

        try:
            review = ReviewRequest.objects.get(id=review_id)
            review.status = 'failed'
            # Convert exception to string for the frontend, but log the trace on server
            review.report_content = {'error': "Internal Server Error. Check logs for details."} 
            review.save()
        except:
            logger.error("Could not update review status to failed (DB might be unreachable).")


# ===== API ENDPOINTS FOR FRONTEND =====

@require_http_methods(["GET"])
def api_reviews_list(request):
    """
    GET /api/reviews/
    Returns list of all reviews with basic info
    """
    try:
        reviews = ReviewRequest.objects.all().order_by('-created_at')
        
        reviews_data = []
        for review in reviews:
            reviews_data.append({
                'id': review.id,
                'repo_url': review.repo_url,
                'role': review.role,
                'status': review.status,
                'score': review.score,
                'verdict': review.report_content.get('verdict', 'PENDING') if review.report_content else 'PENDING',
                'created_at': review.created_at.isoformat()
            })
        
        return JsonResponse({'reviews': reviews_data}, status=200)
        
    except Exception as e:
        logger.exception("Error listing reviews")
        return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def api_review(request):
    """
    POST /api/review/
    Body: {"repo_url": "...", "assignment": "gmail|chartify|...", "project_type": "backend|frontend", "role": "senior_backend|junior_backend|senior_frontend|junior_frontend"}
    Returns: {"review_id": 123, "status": "processing"}
    """
    try:
        data = json.loads(request.body)
        repo_url = data.get('repo_url')
        assignment = data.get('assignment', 'gmail')  # Default to gmail
        project_type = data.get('project_type', 'backend')  # Default to backend
        role = data.get('role', 'senior_backend')  # Default to senior_backend
        
        if not repo_url:
            return JsonResponse({'error': 'repo_url is required'}, status=400)
        
        # Create review request
        review = ReviewRequest.objects.create(
            repo_url=repo_url,
            role=role,
            status='pending'
        )
        
        # Start background thread with all parameters
        thread = threading.Thread(
            target=run_analysis_pipeline, 
            args=(review.id, assignment, project_type, role)
        )
        thread.daemon = True
        thread.start()
        
        return JsonResponse({
            'review_id': review.id,
            'status': 'processing'
        }, status=202)
        
    except json.JSONDecodeError:
        logger.warning("Received invalid JSON in api_review")
        return JsonResponse({'error': 'Invalid JSON format'}, status=400)
    except Exception as e:
        logger.exception("Unhandled error in api_review endpoint")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@require_http_methods(["GET"])
def api_review_status(request, review_id):
    """
    GET /api/review/{review_id}/
    Returns current status or complete results if done.
    """
    try:
        review = get_object_or_404(ReviewRequest, id=review_id)
        
        if review.status == 'completed':
            # Return formatted response with highlighted_lines
            return JsonResponse(review.get_api_response(), status=200)
        
        elif review.status == 'failed':
            error_msg = review.report_content.get('error', 'Unknown error') if review.report_content else 'Unknown error'
            return JsonResponse({
                'status': 'failed',
                'error': error_msg
            }, status=500)
        
        else:  # pending or processing
            return JsonResponse({
                'status': review.status,
                'review_id': review.id
            }, status=202)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["DELETE"])
def api_review_delete(request, review_id):
    """
    DELETE /api/review/{review_id}/
    Deletes a review from the database
    """
    try:
        review = get_object_or_404(ReviewRequest, id=review_id)
        review.delete()
        
        return JsonResponse({
            'message': 'Review deleted successfully',
            'review_id': review_id
        }, status=200)
        
    except Exception as e:
        logger.exception(f"Error deleting review {review_id}")
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def api_review_reevaluate(request, review_id):
    """
    POST /api/review/{review_id}/re-evaluate/
    Re-runs the evaluation for an existing review
    """
    try:
        review = get_object_or_404(ReviewRequest, id=review_id)
        
        # Extract parameters from request body or use defaults
        try:
            data = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            data = {}
        
        assignment = data.get('assignment', 'gmail')
        project_type = data.get('project_type', 'backend')
        role = data.get('role', review.role)  # Use existing role if not provided
        
        # Reset status to pending
        review.status = 'pending'
        review.save()
        
        # Start re-evaluation in background
        thread = threading.Thread(
            target=run_analysis_pipeline,
            args=(review.id, assignment, project_type, role)
        )
        thread.daemon = True
        thread.start()
        
        return JsonResponse({
            'message': 'Re-evaluation started',
            'review_id': review.id,
            'status': 'processing'
        }, status=202)
        
    except Exception as e:
        logger.exception(f"Error re-evaluating review {review_id}")
        return JsonResponse({'error': str(e)}, status=500)


# ===== WEB INTERFACE (Optional) =====

def home(request):
    """Legacy web interface"""
    if request.method == "POST":
        repo = request.POST.get('repo_url')
        role = request.POST.get('role', 'senior_backend')
        assignment = request.POST.get('assignment', 'gmail')
        project_type = request.POST.get('project_type', 'backend')
        
        review = ReviewRequest.objects.create(repo_url=repo, role=role)
        
        thread = threading.Thread(
            target=run_analysis_pipeline, 
            args=(review.id, assignment, project_type, role)
        )
        thread.daemon = True
        thread.start()
        
        return redirect('result_page', review_id=review.id)
        
    return render(request, 'home.html')


def result_page(request, review_id):
    """Legacy web interface"""
    review = get_object_or_404(ReviewRequest, id=review_id)
    return render(request, 'result.html', {'review': review})