"""
Phase 6: Feedback Loop

Collects behavioral metrics (session duration, task completion rate, drop-off points,
conversion behavior) and refines emotional mapping rules based on evidence.

Do NOT optimize for likes or aesthetics. Refine based on behavioral evidence.

No biometric hardware required. No academic research lab requirements.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import hashlib
from collections import defaultdict

from ..core.types import Result
from ..core.logging import get_logger, LogCategory

from .emotional_intent import EmotionalIntent


# ============================================================================
# Enums
# ============================================================================

class AnomalyType(str, Enum):
    """Types of behavioral anomalies"""
    HIGH_DROP_OFF = "high_drop_off"
    LOW_CONVERSION = "low_conversion"
    SHORT_SESSION = "short_session"
    ABANDONED_TASK = "abandoned_task"
    NAVIGATION_LOOP = "navigation_loop"
    ERROR_SPIKE = "error_spike"


class AnomalySeverity(str, Enum):
    """Severity levels for anomalies"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecommendationCategory(str, Enum):
    """Categories for feedback recommendations"""
    TOKEN_ADJUSTMENT = "token_adjustment"
    INTENT_RECLASSIFICATION = "intent_reclassification"
    CULTURAL_OVERRIDE = "cultural_override"
    INDUSTRY_OVERRIDE = "industry_override"
    FLOW_OPTIMIZATION = "flow_optimization"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class SessionMetrics:
    """Session duration metrics"""
    average_seconds: float
    median_seconds: float
    p25_seconds: float
    p75_seconds: float
    total_sessions: int


@dataclass
class TaskCompletionMetrics:
    """Task completion metrics"""
    completion_rate: float
    total_tasks: int
    completed_tasks: int
    abandoned_tasks: int


@dataclass
class DropOffPoint:
    """Drop-off point analysis"""
    page: str
    component: str
    drop_off_rate: float
    total_visitors: int
    drop_off_count: int


@dataclass
class ConversionBehavior:
    """Conversion behavior metrics"""
    conversion_rate: float
    primary_cta_clicks: int
    secondary_cta_clicks: int
    time_to_conversion: Dict[str, float]


@dataclass
class NavigationPattern:
    """Navigation pattern analysis"""
    path: List[str]
    frequency: int
    completion_rate: float


@dataclass
class BehavioralMetrics:
    """Complete behavioral metrics"""
    session_duration: SessionMetrics
    task_completion: TaskCompletionMetrics
    drop_off_points: List[DropOffPoint]
    conversion_behavior: ConversionBehavior
    navigation_patterns: List[NavigationPattern]


@dataclass
class Anomaly:
    """Detected behavioral anomaly"""
    type: AnomalyType
    description: str
    severity: AnomalySeverity
    timestamp: datetime
    metrics: Dict[str, Any]


@dataclass
class FeedbackRecommendation:
    """Recommendation for improving emotional mapping"""
    category: RecommendationCategory
    suggestion: str
    expected_impact: str
    priority: str


@dataclass
class CollectionPeriod:
    """Collection period for metrics"""
    start: datetime
    end: datetime
    duration_days: float


@dataclass
class FeedbackMetrics:
    """Complete feedback metrics record"""
    id: str
    project_id: str
    emotional_intent: EmotionalIntent
    metrics: BehavioralMetrics
    anomalies: List[Anomaly]
    recommendations: List[FeedbackRecommendation]
    collection_period: CollectionPeriod
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class UserSession:
    """Individual user session data"""
    session_id: str
    user_id: Optional[str]
    start_time: datetime
    end_time: datetime
    pages_visited: List[str]
    actions: List[Dict[str, Any]]
    completed_tasks: List[str]
    abandoned_tasks: List[str]
    conversions: List[str]


# ============================================================================
# Thresholds and Rules
# ============================================================================

# Anomaly detection thresholds
ANOMALY_THRESHOLDS = {
    "high_drop_off_rate": 0.5,  # 50% drop-off is high
    "low_conversion_rate": 0.05,  # 5% conversion is low
    "short_session_duration": 30,  # 30 seconds is short
    "high_abandonment_rate": 0.7,  # 70% abandonment is high
    "navigation_loop_count": 3,  # 3 loops is a problem
    "error_rate_threshold": 0.1  # 10% error rate is high
}

# Improvement thresholds
IMPROVEMENT_THRESHOLDS = {
    "min_sessions_for_analysis": 100,
    "min_tasks_for_analysis": 50,
    "min_days_for_analysis": 7
}


# ============================================================================
# Main Class
# ============================================================================

class FeedbackLoop:
    """
    Collects behavioral metrics and refines emotional mapping rules based on evidence.
    
    Do NOT optimize for likes or aesthetics.
    Refine emotional mapping rules based on behavioral evidence.
    """
    
    def __init__(self, artifacts_path: Optional[Path] = None):
        """
        Initialize the feedback loop.
        
        Args:
            artifacts_path: Path to store feedback metrics
        """
        self._logger = get_logger()
        self._artifacts_path = artifacts_path or Path(".mummy_artifacts/resonance")
        self._artifacts_path.mkdir(parents=True, exist_ok=True)
        
        self._sessions: Dict[str, List[UserSession]] = defaultdict(list)
        self._feedback_metrics: Dict[str, FeedbackMetrics] = {}
        self._mapping_adjustments: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Feedback Loop initialized",
            artifacts_path=str(self._artifacts_path)
        )
    
    def record_session(self, session: UserSession) -> Result[bool]:
        """
        Record a user session for analysis.
        
        Args:
            session: User session data
            
        Returns:
            Result indicating success or failure
        """
        try:
            project_id = session.session_id.split("_")[0] if "_" in session.session_id else "default"
            self._sessions[project_id].append(session)
            
            self._logger.debug(
                LogCategory.WORKFLOW,
                "Session recorded",
                session_id=session.session_id,
                project_id=project_id,
                duration=(session.end_time - session.start_time).total_seconds()
            )
            
            return Result.success(True)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to record session: {e}",
                error=str(e)
            )
            return Result.failure(f"Session recording failed: {str(e)}")
    
    def analyze_feedback(
        self,
        project_id: str,
        emotional_intent: EmotionalIntent,
        collection_period: CollectionPeriod
    ) -> Result[FeedbackMetrics]:
        """
        Analyze collected feedback and generate metrics.
        
        Args:
            project_id: Project identifier
            emotional_intent: Emotional intent used
            collection_period: Period of data collection
            
        Returns:
            Result containing FeedbackMetrics or error
        """
        try:
            # Get sessions for this project
            sessions = self._sessions.get(project_id, [])
            
            # Filter by collection period
            filtered_sessions = [
                s for s in sessions
                if collection_period.start <= s.start_time <= collection_period.end
            ]
            
            # Check minimum thresholds
            if len(filtered_sessions) < IMPROVEMENT_THRESHOLDS["min_sessions_for_analysis"]:
                self._logger.warning(
                    LogCategory.WORKFLOW,
                    "Insufficient sessions for analysis",
                    project_id=project_id,
                    sessions=len(filtered_sessions),
                    required=IMPROVEMENT_THRESHOLDS["min_sessions_for_analysis"]
                )
                return Result.failure("Insufficient data for analysis")
            
            # Calculate metrics
            behavioral_metrics = self._calculate_behavioral_metrics(filtered_sessions)
            
            # Detect anomalies
            anomalies = self._detect_anomalies(behavioral_metrics, emotional_intent)
            
            # Generate recommendations
            recommendations = self._generate_recommendations(
                behavioral_metrics, anomalies, emotional_intent
            )
            
            # Generate unique ID
            content_hash = hashlib.md5(
                (project_id + emotional_intent.value + 
                 collection_period.start.isoformat()).encode()
            ).hexdigest()
            metrics_id = f"fm_{content_hash[:16]}"
            
            # Create feedback metrics
            feedback = FeedbackMetrics(
                id=metrics_id,
                project_id=project_id,
                emotional_intent=emotional_intent,
                metrics=behavioral_metrics,
                anomalies=anomalies,
                recommendations=recommendations,
                collection_period=collection_period
            )
            
            # Store metrics
            self._feedback_metrics[project_id] = feedback
            
            # Save to file
            self._save_feedback_metrics(feedback)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Feedback analysis complete",
                project_id=project_id,
                intent=emotional_intent.value,
                sessions=len(filtered_sessions),
                anomalies=len(anomalies),
                recommendations=len(recommendations)
            )
            
            return Result.success(feedback)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to analyze feedback: {e}",
                error=str(e)
            )
            return Result.failure(f"Feedback analysis failed: {str(e)}")
    
    def _calculate_behavioral_metrics(
        self,
        sessions: List[UserSession]
    ) -> BehavioralMetrics:
        """Calculate behavioral metrics from sessions"""
        # Session duration
        durations = [
            (s.end_time - s.start_time).total_seconds()
            for s in sessions
        ]
        durations.sort()
        
        session_metrics = SessionMetrics(
            average_seconds=sum(durations) / len(durations),
            median_seconds=durations[len(durations) // 2],
            p25_seconds=durations[len(durations) // 4],
            p75_seconds=durations[len(durations) * 3 // 4],
            total_sessions=len(sessions)
        )
        
        # Task completion
        all_tasks = sum(len(s.completed_tasks) + len(s.abandoned_tasks) for s in sessions)
        completed_tasks = sum(len(s.completed_tasks) for s in sessions)
        abandoned_tasks = sum(len(s.abandoned_tasks) for s in sessions)
        
        task_metrics = TaskCompletionMetrics(
            completion_rate=completed_tasks / all_tasks if all_tasks > 0 else 0,
            total_tasks=all_tasks,
            completed_tasks=completed_tasks,
            abandoned_tasks=abandoned_tasks
        )
        
        # Drop-off points
        drop_off_points = self._analyze_drop_off_points(sessions)
        
        # Conversion behavior
        conversion_metrics = self._analyze_conversion_behavior(sessions)
        
        # Navigation patterns
        navigation_patterns = self._analyze_navigation_patterns(sessions)
        
        return BehavioralMetrics(
            session_duration=session_metrics,
            task_completion=task_metrics,
            drop_off_points=drop_off_points,
            conversion_behavior=conversion_metrics,
            navigation_patterns=navigation_patterns
        )
    
    def _analyze_drop_off_points(
        self,
        sessions: List[UserSession]
    ) -> List[DropOffPoint]:
        """Analyze drop-off points across sessions"""
        page_visits = defaultdict(int)
        page_drop_offs = defaultdict(int)
        
        for session in sessions:
            for i, page in enumerate(session.pages_visited):
                page_visits[page] += 1
                # If not the last page, count as drop-off
                if i < len(session.pages_visited) - 1:
                    page_drop_offs[page] += 1
        
        drop_off_points = []
        for page, visits in page_visits.items():
            drop_offs = page_drop_offs.get(page, 0)
            drop_off_rate = drop_offs / visits if visits > 0 else 0
            
            if drop_off_rate > ANOMALY_THRESHOLDS["high_drop_off_rate"]:
                drop_off_points.append(DropOffPoint(
                    page=page,
                    component="page",  # Simplified
                    drop_off_rate=drop_off_rate,
                    total_visitors=visits,
                    drop_off_count=drop_offs
                ))
        
        # Sort by drop-off rate
        drop_off_points.sort(key=lambda x: x.drop_off_rate, reverse=True)
        
        return drop_off_points[:10]  # Return top 10
    
    def _analyze_conversion_behavior(
        self,
        sessions: List[UserSession]
    ) -> ConversionBehavior:
        """Analyze conversion behavior"""
        total_sessions = len(sessions)
        sessions_with_conversions = sum(1 for s in sessions if s.conversions)
        
        primary_cta_clicks = sum(
            len([a for a in s.actions if a.get("type") == "cta_click" and a.get("primary")])
            for s in sessions
        )
        secondary_cta_clicks = sum(
            len([a for a in s.actions if a.get("type") == "cta_click" and not a.get("primary")])
            for s in sessions
        )
        
        # Calculate time to conversion
        conversion_times = []
        for session in sessions:
            if session.conversions:
                for action in session.actions:
                    if action.get("type") == "conversion":
                        time_to_convert = (action.get("timestamp", session.end_time) - session.start_time).total_seconds()
                        conversion_times.append(time_to_convert)
        
        time_to_conversion = {}
        if conversion_times:
            conversion_times.sort()
            time_to_conversion = {
                "average_seconds": sum(conversion_times) / len(conversion_times),
                "median_seconds": conversion_times[len(conversion_times) // 2]
            }
        
        return ConversionBehavior(
            conversion_rate=sessions_with_conversions / total_sessions if total_sessions > 0 else 0,
            primary_cta_clicks=primary_cta_clicks,
            secondary_cta_clicks=secondary_cta_clicks,
            time_to_conversion=time_to_conversion
        )
    
    def _analyze_navigation_patterns(
        self,
        sessions: List[UserSession]
    ) -> List[NavigationPattern]:
        """Analyze navigation patterns"""
        pattern_counts = defaultdict(lambda: {"count": 0, "completed": 0})
        
        for session in sessions:
            if len(session.pages_visited) >= 2:
                path = session.pages_visited
                path_key = " -> ".join(path)
                pattern_counts[path_key]["count"] += 1
                
                # Check if session ended with a conversion or task completion
                if session.conversions or session.completed_tasks:
                    pattern_counts[path_key]["completed"] += 1
        
        navigation_patterns = []
        for path_key, data in pattern_counts.items():
            if data["count"] >= 3:  # Only include patterns seen at least 3 times
                navigation_patterns.append(NavigationPattern(
                    path=path_key.split(" -> "),
                    frequency=data["count"],
                    completion_rate=data["completed"] / data["count"]
                ))
        
        # Sort by frequency
        navigation_patterns.sort(key=lambda x: x.frequency, reverse=True)
        
        return navigation_patterns[:20]  # Return top 20
    
    def _detect_anomalies(
        self,
        metrics: BehavioralMetrics,
        emotional_intent: EmotionalIntent
    ) -> List[Anomaly]:
        """Detect behavioral anomalies"""
        anomalies = []
        
        # Check for high drop-off points
        for drop_off in metrics.drop_off_points:
            if drop_off.drop_off_rate > ANOMALY_THRESHOLDS["high_drop_off_rate"]:
                anomalies.append(Anomaly(
                    type=AnomalyType.HIGH_DROP_OFF,
                    description=f"High drop-off rate ({drop_off.drop_off_rate:.1%}) at {drop_off.page}",
                    severity=AnomalySeverity.HIGH if drop_off.drop_off_rate > 0.7 else AnomalySeverity.MEDIUM,
                    timestamp=datetime.now(),
                    metrics={"page": drop_off.page, "drop_off_rate": drop_off.drop_off_rate}
                ))
        
        # Check for low conversion rate
        if metrics.conversion_behavior.conversion_rate < ANOMALY_THRESHOLDS["low_conversion_rate"]:
            anomalies.append(Anomaly(
                type=AnomalyType.LOW_CONVERSION,
                description=f"Low conversion rate ({metrics.conversion_behavior.conversion_rate:.1%})",
                severity=AnomalySeverity.HIGH if metrics.conversion_behavior.conversion_rate < 0.02 else AnomalySeverity.MEDIUM,
                timestamp=datetime.now(),
                metrics={"conversion_rate": metrics.conversion_behavior.conversion_rate}
            ))
        
        # Check for short sessions
        if metrics.session_duration.average_seconds < ANOMALY_THRESHOLDS["short_session_duration"]:
            anomalies.append(Anomaly(
                type=AnomalyType.SHORT_SESSION,
                description=f"Short average session duration ({metrics.session_duration.average_seconds:.1f}s)",
                severity=AnomalySeverity.MEDIUM,
                timestamp=datetime.now(),
                metrics={"average_duration": metrics.session_duration.average_seconds}
            ))
        
        # Check for high task abandonment
        if metrics.task_completion.completion_rate < (1 - ANOMALY_THRESHOLDS["high_abandonment_rate"]):
            anomalies.append(Anomaly(
                type=AnomalyType.ABANDONED_TASK,
                description=f"High task abandonment rate ({1 - metrics.task_completion.completion_rate:.1%})",
                severity=AnomalySeverity.HIGH if metrics.task_completion.completion_rate < 0.2 else AnomalySeverity.MEDIUM,
                timestamp=datetime.now(),
                metrics={"completion_rate": metrics.task_completion.completion_rate}
            ))
        
        return anomalies
    
    def _generate_recommendations(
        self,
        metrics: BehavioralMetrics,
        anomalies: List[Anomaly],
        emotional_intent: EmotionalIntent
    ) -> List[FeedbackRecommendation]:
        """Generate recommendations based on metrics and anomalies"""
        recommendations = []
        
        # Analyze anomalies and generate recommendations
        for anomaly in anomalies:
            if anomaly.type == AnomalyType.HIGH_DROP_OFF:
                recommendations.append(FeedbackRecommendation(
                    category=RecommendationCategory.FLOW_OPTIMIZATION,
                    suggestion=f"Reduce friction at {anomaly.metrics.get('page', 'drop-off point')}",
                    expected_impact="Reduce drop-off rate by 20-30%",
                    priority="high"
                ))
            
            elif anomaly.type == AnomalyType.LOW_CONVERSION:
                recommendations.append(FeedbackRecommendation(
                    category=RecommendationCategory.TOKEN_ADJUSTMENT,
                    suggestion="Consider adjusting color_contrast or animation_speed for better CTA visibility",
                    expected_impact="Increase conversion rate by 10-20%",
                    priority="high"
                ))
            
            elif anomaly.type == AnomalyType.SHORT_SESSION:
                recommendations.append(FeedbackRecommendation(
                    category=RecommendationCategory.TOKEN_ADJUSTMENT,
                    suggestion="Increase semantic_density or adjust spacing_scale to improve engagement",
                    expected_impact="Increase average session duration by 30-50%",
                    priority="medium"
                ))
            
            elif anomaly.type == AnomalyType.ABANDONED_TASK:
                recommendations.append(FeedbackRecommendation(
                    category=RecommendationCategory.FLOW_OPTIMIZATION,
                    suggestion="Simplify task flow and reduce number of steps",
                    expected_impact="Reduce task abandonment by 25-40%",
                    priority="high"
                ))
        
        # Analyze navigation patterns for recommendations
        for pattern in metrics.navigation_patterns[:5]:
            if pattern.completion_rate < 0.5 and pattern.frequency > 10:
                recommendations.append(FeedbackRecommendation(
                    category=RecommendationCategory.FLOW_OPTIMIZATION,
                    suggestion=f"Optimize navigation path: {' -> '.join(pattern.path)}",
                    expected_impact="Improve completion rate for this path by 20-30%",
                    priority="medium"
                ))
        
        return recommendations
    
    def _save_feedback_metrics(self, metrics: FeedbackMetrics) -> None:
        """Save feedback metrics to file"""
        file_path = self._artifacts_path / f"feedback_{metrics.project_id}_{metrics.id}.json"
        with open(file_path, 'w') as f:
            json.dump(self.to_dict(metrics), indent=2)
    
    def get_feedback_metrics(self, project_id: str) -> Optional[FeedbackMetrics]:
        """Get feedback metrics for a project"""
        return self._feedback_metrics.get(project_id)
    
    def get_mapping_adjustments(
        self,
        emotional_intent: EmotionalIntent
    ) -> List[Dict[str, Any]]:
        """Get mapping adjustments for an emotional intent"""
        return self._mapping_adjustments.get(emotional_intent.value, [])
    
    def apply_mapping_adjustment(
        self,
        emotional_intent: EmotionalIntent,
        adjustment: Dict[str, Any]
    ) -> Result[bool]:
        """
        Apply a mapping adjustment based on feedback.
        
        Args:
            emotional_intent: The emotional intent to adjust
            adjustment: The adjustment to apply
            
        Returns:
            Result indicating success or failure
        """
        try:
            self._mapping_adjustments[emotional_intent.value].append({
                "adjustment": adjustment,
                "applied_at": datetime.now().isoformat()
            })
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Mapping adjustment applied",
                intent=emotional_intent.value,
                adjustment=adjustment
            )
            
            return Result.success(True)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to apply mapping adjustment: {e}",
                error=str(e)
            )
            return Result.failure(f"Mapping adjustment failed: {str(e)}")
    
    def to_dict(self, metrics: FeedbackMetrics) -> Dict[str, Any]:
        """Convert feedback metrics to dictionary for JSON serialization"""
        return {
            "id": metrics.id,
            "project_id": metrics.project_id,
            "emotional_intent": metrics.emotional_intent.value,
            "metrics": {
                "session_duration": {
                    "average_seconds": metrics.metrics.session_duration.average_seconds,
                    "median_seconds": metrics.metrics.session_duration.median_seconds,
                    "p25_seconds": metrics.metrics.session_duration.p25_seconds,
                    "p75_seconds": metrics.metrics.session_duration.p75_seconds,
                    "total_sessions": metrics.metrics.session_duration.total_sessions
                },
                "task_completion": {
                    "completion_rate": metrics.metrics.task_completion.completion_rate,
                    "total_tasks": metrics.metrics.task_completion.total_tasks,
                    "completed_tasks": metrics.metrics.task_completion.completed_tasks,
                    "abandoned_tasks": metrics.metrics.task_completion.abandoned_tasks
                },
                "drop_off_points": [
                    {
                        "page": d.page,
                        "component": d.component,
                        "drop_off_rate": d.drop_off_rate,
                        "total_visitors": d.total_visitors,
                        "drop_off_count": d.drop_off_count
                    }
                    for d in metrics.metrics.drop_off_points
                ],
                "conversion_behavior": {
                    "conversion_rate": metrics.metrics.conversion_behavior.conversion_rate,
                    "primary_cta_clicks": metrics.metrics.conversion_behavior.primary_cta_clicks,
                    "secondary_cta_clicks": metrics.metrics.conversion_behavior.secondary_cta_clicks,
                    "time_to_conversion": metrics.metrics.conversion_behavior.time_to_conversion
                },
                "navigation_patterns": [
                    {
                        "path": n.path,
                        "frequency": n.frequency,
                        "completion_rate": n.completion_rate
                    }
                    for n in metrics.metrics.navigation_patterns
                ]
            },
            "anomalies": [
                {
                    "type": a.type.value,
                    "description": a.description,
                    "severity": a.severity.value,
                    "timestamp": a.timestamp.isoformat(),
                    "metrics": a.metrics
                }
                for a in metrics.anomalies
            ],
            "recommendations": [
                {
                    "category": r.category.value,
                    "suggestion": r.suggestion,
                    "expected_impact": r.expected_impact,
                    "priority": r.priority
                }
                for r in metrics.recommendations
            ],
            "collection_period": {
                "start": metrics.collection_period.start.isoformat(),
                "end": metrics.collection_period.end.isoformat(),
                "duration_days": metrics.collection_period.duration_days
            },
            "timestamp": metrics.timestamp.isoformat()
        }


# ============================================================================
# Utility Functions
# ============================================================================

def create_feedback_loop(artifacts_path: Optional[Path] = None) -> FeedbackLoop:
    """Factory function to create a feedback loop"""
    return FeedbackLoop(artifacts_path)


def create_collection_period(
    start: datetime,
    end: datetime
) -> CollectionPeriod:
    """Factory function to create a collection period"""
    duration = (end - start).total_seconds() / 86400  # Convert to days
    return CollectionPeriod(
        start=start,
        end=end,
        duration_days=duration
    )
