"""
Skill Learning Module for MUMMY

Enables agents to learn skills dynamically based on:
- Task context and requirements
- Execution feedback and success metrics
- Skill usage patterns
- Agent performance history

This module provides:
- Skill learning records tracking
- Learning metrics and analytics
- Agent skill profiles
- Skill recommendation based on learning history
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import threading

from .logging import get_logger, LogCategory
from .types import Result, Skill


class LearningStatus(Enum):
    """Status of skill learning"""
    NOT_LEARNED = "not_learned"
    LEARNING = "learning"
    LEARNED = "learned"
    NEEDS_REVIEW = "needs_review"
    MASTERED = "mastered"


class LearningSource(Enum):
    """Source of skill learning"""
    TASK_CONTEXT = "task_context"
    MANUAL = "manual"
    RECOMMENDATION = "recommendation"
    FEEDBACK = "feedback"
    AUTO_DISCOVERY = "auto_discovery"


@dataclass
class SkillLearningRecord:
    """Record of a skill being learned"""
    skill_id: str
    agent_name: str
    learned_at: datetime
    status: LearningStatus
    source: LearningSource
    task_context: str
    success_rate: float = 0.0
    usage_count: int = 0
    last_used: Optional[datetime] = None
    proficiency_score: float = 0.0
    error_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'skill_id': self.skill_id,
            'agent_name': self.agent_name,
            'learned_at': self.learned_at.isoformat(),
            'status': self.status.value,
            'source': self.source.value,
            'task_context': self.task_context,
            'success_rate': self.success_rate,
            'usage_count': self.usage_count,
            'last_used': self.last_used.isoformat() if self.last_used else None,
            'proficiency_score': self.proficiency_score,
            'error_count': self.error_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SkillLearningRecord:
        """Create from dictionary"""
        return cls(
            skill_id=data['skill_id'],
            agent_name=data['agent_name'],
            learned_at=datetime.fromisoformat(data['learned_at']),
            status=LearningStatus(data['status']),
            source=LearningSource(data['source']),
            task_context=data['task_context'],
            success_rate=data.get('success_rate', 0.0),
            usage_count=data.get('usage_count', 0),
            last_used=datetime.fromisoformat(data['last_used']) if data.get('last_used') else None,
            proficiency_score=data.get('proficiency_score', 0.0),
            error_count=data.get('error_count', 0)
        )


@dataclass
class LearningMetrics:
    """Metrics for skill learning"""
    total_skills_learned: int = 0
    total_usage_count: int = 0
    average_success_rate: float = 0.0
    skills_mastered: int = 0
    skills_needing_review: int = 0
    last_learning_session: Optional[datetime] = None
    learning_streak: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'total_skills_learned': self.total_skills_learned,
            'total_usage_count': self.total_usage_count,
            'average_success_rate': self.average_success_rate,
            'skills_mastered': self.skills_mastered,
            'skills_needing_review': self.skills_needing_review,
            'last_learning_session': self.last_learning_session.isoformat() if self.last_learning_session else None,
            'learning_streak': self.learning_streak
        }


@dataclass
class AgentSkillProfile:
    """Profile of an agent's skill competencies"""
    agent_name: str
    learned_skills: Dict[str, SkillLearningRecord] = field(default_factory=dict)
    preferred_categories: List[str] = field(default_factory=list)
    skill_gaps: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def get_skills_by_status(self, status: LearningStatus) -> List[SkillLearningRecord]:
        """Get skills by learning status"""
        return [r for r in self.learned_skills.values() if r.status == status]
    
    def get_mastered_skills(self) -> List[str]:
        """Get list of mastered skill IDs"""
        return [
            r.skill_id for r in self.learned_skills.values() 
            if r.status == LearningStatus.MASTERED
        ]
    
    def get_proficiency_score(self) -> float:
        """Calculate overall proficiency score"""
        if not self.learned_skills:
            return 0.0
        total = sum(r.proficiency_score for r in self.learned_skills.values())
        return total / len(self.learned_skills)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'agent_name': self.agent_name,
            'learned_skills': {k: v.to_dict() for k, v in self.learned_skills.items()},
            'preferred_categories': self.preferred_categories,
            'skill_gaps': self.skill_gaps,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> AgentSkillProfile:
        """Create from dictionary"""
        learned_skills = {
            k: SkillLearningRecord.from_dict(v) 
            for k, v in data.get('learned_skills', {}).items()
        }
        return cls(
            agent_name=data['agent_name'],
            learned_skills=learned_skills,
            preferred_categories=data.get('preferred_categories', []),
            skill_gaps=data.get('skill_gaps', []),
            created_at=datetime.fromisoformat(data.get('created_at', datetime.now().isoformat())),
            updated_at=datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        )


class SkillLearningEngine:
    """
    Engine for managing skill learning for agents.
    
    Features:
    - Track skill learning history
    - Calculate proficiency scores
    - Recommend new skills based on learning history
    - Persist learning data across sessions
    """
    
    def __init__(
        self,
        storage_path: Optional[Path] = None,
        proficiency_decay_days: int = 30,
        mastery_threshold: float = 0.9,
        review_threshold: float = 0.4
    ):
        """
        Initialize skill learning engine
        
        Args:
            storage_path: Path to store learning data
            proficiency_decay_days: Days before proficiency starts decaying
            mastery_threshold: Score threshold for mastering a skill
            review_threshold: Score threshold for needing review
        """
        self._logger = get_logger()
        self._storage_path = storage_path
        self._proficiency_decay_days = proficiency_decay_days
        self._mastery_threshold = mastery_threshold
        self._review_threshold = review_threshold
        
        # In-memory storage
        self._agent_profiles: Dict[str, AgentSkillProfile] = {}
        self._lock = threading.RLock()
        
        # Load existing profiles if storage path provided
        if storage_path:
            self._load_profiles()
        
        self._logger.info(
            LogCategory.SKILLS,
            f"Skill Learning Engine initialized with {len(self._agent_profiles)} profiles",
            profile_count=len(self._agent_profiles)
        )
    
    def _get_profile_path(self, agent_name: str) -> Path:
        """Get path for agent profile storage"""
        if self._storage_path:
            return self._storage_path / f"{agent_name}_profile.json"
        return Path(f".agent/skills/profiles/{agent_name}_profile.json")
    
    def _load_profiles(self) -> None:
        """Load all agent profiles from storage"""
        if not self._storage_path:
            return
            
        try:
            self._storage_path.mkdir(parents=True, exist_ok=True)
            
            for profile_file in self._storage_path.glob("*_profile.json"):
                try:
                    with open(profile_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        profile = AgentSkillProfile.from_dict(data)
                        self._agent_profiles[profile.agent_name] = profile
                        
                    self._logger.debug(
                        LogCategory.SKILLS,
                        f"Loaded profile for agent: {profile.agent_name}",
                        skills_count=len(profile.learned_skills)
                    )
                except Exception as e:
                    self._logger.warning(
                        LogCategory.SKILLS,
                        f"Failed to load profile {profile_file}: {e}"
                    )
                    
        except Exception as e:
            self._logger.warning(
                LogCategory.SKILLS,
                f"Failed to load profiles: {e}"
            )
    
    def _save_profile(self, agent_name: str) -> None:
        """Save agent profile to storage"""
        if not self._storage_path or agent_name not in self._agent_profiles:
            return
            
        try:
            profile = self._agent_profiles[agent_name]
            profile_path = self._get_profile_path(agent_name)
            profile_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(profile_path, 'w', encoding='utf-8') as f:
                json.dump(profile.to_dict(), f, indent=2)
                
            self._logger.debug(
                LogCategory.SKILLS,
                f"Saved profile for agent: {agent_name}"
            )
            
        except Exception as e:
            self._logger.warning(
                LogCategory.SKILLS,
                f"Failed to save profile for {agent_name}: {e}"
            )
    
    def get_or_create_profile(self, agent_name: str) -> AgentSkillProfile:
        """Get or create agent skill profile"""
        with self._lock:
            if agent_name not in self._agent_profiles:
                self._agent_profiles[agent_name] = AgentSkillProfile(agent_name=agent_name)
                self._logger.info(
                    LogCategory.SKILLS,
                    f"Created new skill profile for agent: {agent_name}"
                )
            return self._agent_profiles[agent_name]
    
    def learn_skill(
        self,
        skill_id: str,
        agent_name: str,
        task_context: str,
        source: LearningSource = LearningSource.TASK_CONTEXT
    ) -> Result[SkillLearningRecord]:
        """
        Record that an agent has learned a skill
        
        Args:
            skill_id: ID of the skill
            agent_name: Name of the agent
            task_context: Context in which skill was learned
            source: Source of the learning
            
        Returns:
            Result with learning record
        """
        try:
            with self._lock:
                profile = self.get_or_create_profile(agent_name)
                
                # Check if already learned
                if skill_id in profile.learned_skills:
                    existing = profile.learned_skills[skill_id]
                    # Update existing record
                    existing.usage_count += 1
                    existing.last_used = datetime.now()
                    existing.status = LearningStatus.LEARNED
                    
                    self._logger.debug(
                        LogCategory.SKILLS,
                        f"Updated existing skill learning: {agent_name} -> {skill_id}",
                        usage_count=existing.usage_count
                    )
                    
                    self._save_profile(agent_name)
                    return Result.success(existing)
                
                # Create new learning record
                record = SkillLearningRecord(
                    skill_id=skill_id,
                    agent_name=agent_name,
                    learned_at=datetime.now(),
                    status=LearningStatus.LEARNED,
                    source=source,
                    task_context=task_context,
                    usage_count=1,
                    last_used=datetime.now(),
                    proficiency_score=0.5  # Initial proficiency
                )
                
                profile.learned_skills[skill_id] = record
                profile.updated_at = datetime.now()
                
                self._logger.info(
                    LogCategory.SKILLS,
                    f"Agent {agent_name} learned skill: {skill_id}",
                    source=source.value
                )
                
                self._save_profile(agent_name)
                return Result.success(record)
                
        except Exception as e:
            return Result.failure(f"Failed to record skill learning: {e}")
    
    def record_skill_usage(
        self,
        skill_id: str,
        agent_name: str,
        success: bool,
        error_message: Optional[str] = None
    ) -> Result[None]:
        """
        Record usage of a skill and update proficiency
        
        Args:
            skill_id: ID of the skill
            agent_name: Name of the agent
            success: Whether the skill usage was successful
            error_message: Error message if failed
            
        Returns:
            Result indicating success/failure
        """
        try:
            with self._lock:
                profile = self.get_or_create_profile(agent_name)
                
                if skill_id not in profile.learned_skills:
                    return Result.failure(f"Skill {skill_id} not learned by agent {agent_name}")
                
                record = profile.learned_skills[skill_id]
                record.usage_count += 1
                record.last_used = datetime.now()
                
                # Update success rate
                if success:
                    record.success_rate = (
                        (record.success_rate * (record.usage_count - 1) + 1.0) 
                        / record.usage_count
                    )
                else:
                    record.error_count += 1
                    record.success_rate = (
                        (record.success_rate * (record.usage_count - 1)) 
                        / record.usage_count
                    )
                
                # Calculate proficiency score
                record.proficiency_score = self._calculate_proficiency(record)
                
                # Update status based on proficiency
                if record.proficiency_score >= self._mastery_threshold:
                    record.status = LearningStatus.MASTERED
                elif record.proficiency_score < self._review_threshold:
                    record.status = LearningStatus.NEEDS_REVIEW
                else:
                    record.status = LearningStatus.LEARNED
                
                profile.updated_at = datetime.now()
                
                self._logger.debug(
                    LogCategory.SKILLS,
                    f"Recorded skill usage: {agent_name} -> {skill_id}",
                    success=success,
                    proficiency=record.proficiency_score
                )
                
                self._save_profile(agent_name)
                return Result.success(None)
                
        except Exception as e:
            return Result.failure(f"Failed to record skill usage: {e}")
    
    def _calculate_proficiency(self, record: SkillLearningRecord) -> float:
        """Calculate proficiency score for a learning record"""
        # Base score from success rate
        success_weight = 0.5
        usage_weight = 0.3
        recency_weight = 0.2
        
        # Success rate component
        success_score = record.success_rate * success_weight
        
        # Usage count component (logarithmic scale)
        usage_score = min(1.0, (record.usage_count / 10) * usage_weight)
        
        # Recency component
        if record.last_used:
            days_since_use = (datetime.now() - record.last_used).days
            if days_since_use < self._proficiency_decay_days:
                recency_score = (1 - (days_since_use / self._proficiency_decay_days)) * recency_weight
            else:
                recency_score = 0.0
        else:
            recency_score = 0.0
        
        return min(1.0, success_score + usage_score + recency_score)
    
    def get_agent_skills(
        self,
        agent_name: str,
        status: Optional[LearningStatus] = None
    ) -> List[SkillLearningRecord]:
        """
        Get skills for an agent, optionally filtered by status
        
        Args:
            agent_name: Name of the agent
            status: Optional status filter
            
        Returns:
            List of learning records
        """
        profile = self.get_or_create_profile(agent_name)
        
        if status:
            return profile.get_skills_by_status(status)
        
        return list(profile.learned_skills.values())
    
    def get_metrics(self, agent_name: str) -> LearningMetrics:
        """
        Get learning metrics for an agent
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Learning metrics
        """
        profile = self.get_or_create_profile(agent_name)
        
        skills = list(profile.learned_skills.values())
        
        if not skills:
            return LearningMetrics()
        
        total_usage = sum(s.usage_count for s in skills)
        success_rates = [s.success_rate for s in skills if s.usage_count > 0]
        avg_success = sum(success_rates) / len(success_rates) if success_rates else 0.0
        
        metrics = LearningMetrics(
            total_skills_learned=len(skills),
            total_usage_count=total_usage,
            average_success_rate=avg_success,
            skills_mastered=len(profile.get_mastered_skills()),
            skills_needing_review=len(profile.get_skills_by_status(LearningStatus.NEEDS_REVIEW)),
            last_learning_session=profile.updated_at
        )
        
        return metrics
    
    def recommend_skills(
        self,
        agent_name: str,
        task_context: str,
        available_skill_ids: List[str],
        limit: int = 5
    ) -> Result[List[str]]:
        """
        Recommend new skills for an agent based on learning history
        
        Args:
            agent_name: Name of the agent
            task_context: Current task context
            available_skill_ids: IDs of skills that can be learned
            limit: Maximum recommendations
            
        Returns:
            Result with list of recommended skill IDs
        """
        try:
            profile = self.get_or_create_profile(agent_name)
            
            # Filter out already learned skills
            already_learned = set(profile.learned_skills.keys())
            candidates = [s for s in available_skill_ids if s not in already_learned]
            
            if not candidates:
                return Result.success([])
            
            # Score candidates based on multiple factors
            scored = []
            
            # Get mastered skills to find related ones
            mastered = profile.get_mastered_skills()
            
            # Analyze task context
            task_lower = task_context.lower()
            
            for skill_id in candidates:
                score = 0.0
                
                # Bonus for skills related to mastered ones (same category)
                # This would require category info from skill index
                
                # Bonus for skills matching task context
                if skill_id.lower().replace('-', '_') in task_lower:
                    score += 3.0
                
                # Bonus for skills not learned for a long time (diversity)
                if skill_id not in profile.learned_skills:
                    score += 1.0  # New skill bonus
                
                # Penalty for skills with low success rate in history
                low_performance_skills = [
                    r.skill_id for r in profile.learned_skills.values()
                    if r.success_rate < 0.5
                ]
                # Not a direct penalty, but prefer different skills
                
                scored.append((skill_id, score))
            
            # Sort by score and return top N
            scored.sort(key=lambda x: x[1], reverse=True)
            recommendations = [s[0] for s in scored[:limit]]
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Recommended {len(recommendations)} skills for {agent_name}",
                recommendations=recommendations
            )
            
            return Result.success(recommendations)
            
        except Exception as e:
            return Result.failure(f"Failed to recommend skills: {e}")
    
    def mark_for_review(self, skill_id: str, agent_name: str) -> Result[None]:
        """Mark a skill as needing review"""
        try:
            with self._lock:
                profile = self.get_or_create_profile(agent_name)
                
                if skill_id not in profile.learned_skills:
                    return Result.failure(f"Skill {skill_id} not learned")
                
                record = profile.learned_skills[skill_id]
                record.status = LearningStatus.NEEDS_REVIEW
                profile.updated_at = datetime.now()
                
                self._save_profile(agent_name)
                return Result.success(None)
                
        except Exception as e:
            return Result.failure(f"Failed to mark skill for review: {e}")
    
    def refresh_proficiency(self, agent_name: str) -> Result[int]:
        """
        Refresh proficiency scores for all skills of an agent
        
        Returns:
            Result with count of updated skills
        """
        try:
            with self._lock:
                profile = self.get_or_create_profile(agent_name)
                updated_count = 0
                
                for record in profile.learned_skills.values():
                    old_score = record.proficiency_score
                    record.proficiency_score = self._calculate_proficiency(record)
                    
                    # Update status
                    if record.proficiency_score >= self._mastery_threshold:
                        record.status = LearningStatus.MASTERED
                    elif record.proficiency_score < self._review_threshold:
                        record.status = LearningStatus.NEEDS_REVIEW
                    
                    if old_score != record.proficiency_score:
                        updated_count += 1
                
                profile.updated_at = datetime.now()
                
                if updated_count > 0:
                    self._save_profile(agent_name)
                
                return Result.success(updated_count)
                
        except Exception as e:
            return Result.failure(f"Failed to refresh proficiency: {e}")
    
    def clear_profile(self, agent_name: str) -> Result[None]:
        """Clear skill profile for an agent"""
        try:
            with self._lock:
                if agent_name in self._agent_profiles:
                    del self._agent_profiles[agent_name]
                    
                    # Delete storage file
                    profile_path = self._get_profile_path(agent_name)
                    if profile_path.exists():
                        profile_path.unlink()
                    
                    self._logger.info(
                        LogCategory.SKILLS,
                        f"Cleared skill profile for agent: {agent_name}"
                    )
                    
                return Result.success(None)
                
        except Exception as e:
            return Result.failure(f"Failed to clear profile: {e}")
    
    def get_all_profiles(self) -> Dict[str, AgentSkillProfile]:
        """Get all agent profiles"""
        return self._agent_profiles.copy()


# Global instance
_skill_learning_engine: Optional[SkillLearningEngine] = None


def get_skill_learning_engine(
    storage_path: Optional[Path] = None,
    proficiency_decay_days: int = 30,
    mastery_threshold: float = 0.9,
    review_threshold: float = 0.4
) -> SkillLearningEngine:
    """Get or create global skill learning engine instance"""
    global _skill_learning_engine
    
    if _skill_learning_engine is None:
        if storage_path is None:
            storage_path = Path(__file__).parent.parent.parent / ".agent" / "skills" / "profiles"
        
        _skill_learning_engine = SkillLearningEngine(
            storage_path=storage_path,
            proficiency_decay_days=proficiency_decay_days,
            mastery_threshold=mastery_threshold,
            review_threshold=review_threshold
        )
    
    return _skill_learning_engine


__all__ = [
    'SkillLearningEngine',
    'SkillLearningRecord',
    'LearningMetrics',
    'AgentSkillProfile',
    'LearningStatus',
    'LearningSource',
    'get_skill_learning_engine',
]
