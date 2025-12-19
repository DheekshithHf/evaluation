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

def run_analysis_pipeline(review_id):
    """
    Background thread that runs the review.
    Called by api_review view below.
    """
    print(f"🚀 [Thread] Starting Review #{review_id}")
    
    try:
        review = ReviewRequest.objects.get(id=review_id)
        review.status = 'processing'
        review.save()
        
        current_dir = Path(__file__).parent
        role = review.role.lower()
        rules_file = current_dir / 'config' / 'roles' / f'{role}.md'
        
        #BACKEND 
        assignment_file = current_dir / 'config' / 'assignment' / 'gmail.md'
        
        #FRONTEND
        # assignment_file = current_dir / 'config' / 'assignment' / 'chartify.md'

        if rules_file.exists():
            with open(rules_file, 'r') as f:
                global_rules = f.read()
        else:
            global_rules = "Standard evaluation criteria"

        
        if assignment_file.exists():
            with open(assignment_file, 'r') as f:
                assignment_context = f.read()
        else:
            assignment_context = "No specific assignment context provided"
                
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

@csrf_exempt
@require_http_methods(["POST"])
def api_review(request):
    """
    POST /api/review/
    Body: {"repo_url": "...", "role": "senior|intern"}
    Returns: {"review_id": 123, "status": "processing"}
    """
    try:
        data = json.loads(request.body)
        repo_url = data.get('repo_url')
        role = data.get('role', 'senior')  # Default to senior
        
        TYPE = "backend"
        # TYPE = "frontend"
        if not repo_url:
            return JsonResponse({'error': 'repo_url is required'}, status=400)
        
       
        
        #BACKEND
        role = 'senior_' + TYPE
        
        #FROTNEND 
        # role = 'junior_frontend'

        
        # Create review request
        review = ReviewRequest.objects.create(
            repo_url=repo_url,
            role=role,
            status='pending'
        )
        
        # Start background thread
        thread = threading.Thread(target=run_analysis_pipeline, args=(review.id,))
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


# ===== WEB INTERFACE (Optional) =====

def home(request):
    """Legacy web interface"""
    if request.method == "POST":
        repo = request.POST.get('repo_url')
        role = request.POST.get('role', 'senior')
        
        review = ReviewRequest.objects.create(repo_url=repo, role=role)
        
        thread = threading.Thread(target=run_analysis_pipeline, args=(review.id,))
        thread.daemon = True
        thread.start()
        
        return redirect('result_page', review_id=review.id)
        
    return render(request, 'home.html')


def result_page(request, review_id):
    """Legacy web interface"""
    review = get_object_or_404(ReviewRequest, id=review_id)
    return render(request, 'result.html', {'review': review})