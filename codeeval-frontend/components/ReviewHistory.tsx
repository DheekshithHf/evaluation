// components/ReviewHistory.tsx
import React, { useState, useEffect } from 'react';
import { ReviewSummary } from '../types';
import { fetchAllReviews, deleteReview, reevaluateReview } from '../services/geminiService';
import { 
  Eye, 
  Trash2, 
  RefreshCw, 
  Clock, 
  CheckCircle, 
  XCircle, 
  Loader, 
  Calendar,
  Award,
  FileText,
  AlertCircle
} from 'lucide-react';

interface ReviewHistoryProps {
  onViewReport: (reviewId: number) => void;
  onStartNewReview: () => void;
  onReevaluate: (reviewId: number) => void;
}

export const ReviewHistory: React.FC<ReviewHistoryProps> = ({ onViewReport, onStartNewReview, onReevaluate }) => {
  const [reviews, setReviews] = useState<ReviewSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [reevaluatingId, setReevaluatingId] = useState<number | null>(null);

  const loadReviews = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchAllReviews();
      setReviews(data);
    } catch (err) {
      setError('Failed to load reviews');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReviews();
  }, []);

  const handleDelete = async (reviewId: number) => {
    if (!confirm('Are you sure you want to delete this review?')) {
      return;
    }

    try {
      setDeletingId(reviewId);
      await deleteReview(reviewId);
      setReviews(reviews.filter(r => r.id !== reviewId));
    } catch (err) {
      alert('Failed to delete review');
      console.error(err);
    } finally {
      setDeletingId(null);
    }
  };

  const handleReevaluate = async (reviewId: number) => {
    try {
      setReevaluatingId(reviewId);
      // Trigger the re-evaluation on backend
      await reevaluateReview(reviewId, 'gmail', 'backend', 'senior_backend');
      // Call parent callback to show agent simulation
      onReevaluate(reviewId);
    } catch (err) {
      alert('Failed to start re-evaluation');
      console.error(err);
      setReevaluatingId(null);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'failed':
        return <XCircle className="w-5 h-5 text-red-500" />;
      case 'processing':
        return <Loader className="w-5 h-5 text-blue-500 animate-spin" />;
      default:
        return <Clock className="w-5 h-5 text-gray-400" />;
    }
  };

  const getVerdictBadge = (verdict: string, score: number) => {
    const isHire = verdict.toLowerCase().includes('hire') && !verdict.toLowerCase().includes('no');
    
    if (isHire) {
      return (
        <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-green-100 dark:bg-green-500/20 text-green-700 dark:text-green-400 text-sm font-semibold">
          <Award className="w-4 h-4" />
          <span>HIRE - {score}%</span>
        </div>
      );
    }
    
    return (
      <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-red-100 dark:bg-red-500/20 text-red-700 dark:text-red-400 text-sm font-semibold">
        <XCircle className="w-4 h-4" />
        <span>NO HIRE - {score}%</span>
      </div>
    );
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { 
      month: 'short', 
      day: 'numeric', 
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-80px)] flex items-center justify-center bg-white dark:bg-hf-dark">
        <div className="text-center">
          <Loader className="w-12 h-12 text-hf-orange animate-spin mx-auto mb-4" />
          <p className="text-gray-600 dark:text-gray-400">Loading reviews...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-[calc(100vh-80px)] flex items-center justify-center bg-white dark:bg-hf-dark">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
          <p className="text-red-600 dark:text-red-400 mb-4">{error}</p>
          <button
            onClick={loadReviews}
            className="px-6 py-2 bg-hf-orange text-white rounded-full font-semibold hover:bg-orange-600 transition-all"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-80px)] bg-white dark:bg-hf-dark transition-colors duration-700">
      {/* Background elements */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        <div className="absolute inset-0 opacity-0 dark:opacity-100 transition-opacity duration-700">
          <div className="absolute top-[-20%] left-[-10%] w-[60vw] h-[60vw] bg-hf-orange/5 rounded-full blur-[120px] animate-blob"></div>
          <div className="absolute top-[10%] right-[-20%] w-[50vw] h-[50vw] bg-indigo-900/20 rounded-full blur-[100px] animate-blob animation-delay-2000"></div>
        </div>
      </div>

      <div className="relative max-w-7xl mx-auto px-6 py-12">
        {/* Header */}
        <div className="mb-12">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-4xl md:text-5xl font-extrabold text-gray-900 dark:text-white mb-2">
                Review History
              </h1>
              <p className="text-lg text-gray-600 dark:text-gray-400">
                View, manage, and re-evaluate past code reviews
              </p>
            </div>
            <button
              onClick={onStartNewReview}
              className="flex items-center gap-2 px-6 py-3 bg-hf-orange text-white rounded-full font-semibold hover:bg-orange-600 transition-all shadow-lg hover:shadow-orange-500/30"
            >
              <FileText className="w-5 h-5" />
              New Review
            </button>
          </div>
        </div>

        {/* Reviews Grid */}
        {reviews.length === 0 ? (
          <div className="text-center py-20">
            <FileText className="w-16 h-16 text-gray-300 dark:text-gray-700 mx-auto mb-4" />
            <h3 className="text-xl font-semibold text-gray-700 dark:text-gray-300 mb-2">
              No reviews yet
            </h3>
            <p className="text-gray-500 dark:text-gray-500 mb-6">
              Start your first code review to see it here
            </p>
            <button
              onClick={onStartNewReview}
              className="px-6 py-3 bg-hf-orange text-white rounded-full font-semibold hover:bg-orange-600 transition-all"
            >
              Create First Review
            </button>
          </div>
        ) : (
          <div className="grid gap-6">
            {reviews.map((review) => (
              <div
                key={review.id}
                className="bg-white dark:bg-[#0A0A0A] border border-gray-200 dark:border-white/10 rounded-2xl p-6 hover:shadow-lg dark:hover:shadow-orange-500/10 transition-all duration-300"
              >
                <div className="flex items-start justify-between gap-6">
                  {/* Left: Review Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-3">
                      {getStatusIcon(review.status)}
                      <h3 className="text-lg font-semibold text-gray-900 dark:text-white truncate">
                        {review.repo_url}
                      </h3>
                    </div>

                    <div className="flex flex-wrap items-center gap-4 text-sm text-gray-600 dark:text-gray-400">
                      <div className="flex items-center gap-2">
                        <Calendar className="w-4 h-4" />
                        {formatDate(review.created_at)}
                      </div>
                      <div className="px-3 py-1 rounded-full bg-gray-100 dark:bg-white/5 font-medium">
                        {review.role}
                      </div>
                      <div className="px-3 py-1 rounded-full bg-blue-100 dark:bg-blue-500/20 text-blue-700 dark:text-blue-400 font-medium capitalize">
                        {review.status}
                      </div>
                    </div>

                    {review.status === 'completed' && (
                      <div className="mt-4">
                        {getVerdictBadge(review.verdict, review.score)}
                      </div>
                    )}
                  </div>

                  {/* Right: Action Buttons */}
                  <div className="flex items-center gap-2">
                    {review.status === 'completed' && (
                      <button
                        onClick={() => onViewReport(review.id)}
                        className="flex items-center gap-2 px-4 py-2 bg-blue-500 text-white rounded-lg font-semibold hover:bg-blue-600 transition-all"
                        title="View Report"
                      >
                        <Eye className="w-4 h-4" />
                        View
                      </button>
                    )}

                    <button
                      onClick={() => handleReevaluate(review.id)}
                      disabled={reevaluatingId === review.id}
                      className="flex items-center gap-2 px-4 py-2 bg-orange-500 text-white rounded-lg font-semibold hover:bg-orange-600 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                      title="Re-evaluate"
                    >
                      <RefreshCw className={`w-4 h-4 ${reevaluatingId === review.id ? 'animate-spin' : ''}`} />
                      {reevaluatingId === review.id ? 'Re-evaluating...' : 'Re-evaluate'}
                    </button>

                    <button
                      onClick={() => handleDelete(review.id)}
                      disabled={deletingId === review.id}
                      className="flex items-center gap-2 px-4 py-2 bg-red-500 text-white rounded-lg font-semibold hover:bg-red-600 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                      title="Delete"
                    >
                      <Trash2 className="w-4 h-4" />
                      {deletingId === review.id ? 'Deleting...' : 'Delete'}
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
