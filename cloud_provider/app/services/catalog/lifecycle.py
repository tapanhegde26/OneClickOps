"""
SSM Platform - Environment Lifecycle Manager
Phase 4: Platform Engineering

Manages environment lifecycle including TTL, scheduling, and cleanup.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import asyncio

from app.core.logging import get_logger

logger = get_logger(__name__)


class LifecycleState(str, Enum):
    """Environment lifecycle states"""
    PENDING = "pending"
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    SCHEDULED_STOP = "scheduled_stop"
    STOPPED = "stopped"
    SCHEDULED_DELETE = "scheduled_delete"
    DELETING = "deleting"
    DELETED = "deleted"
    ERROR = "error"


class LifecycleAction(str, Enum):
    """Lifecycle actions"""
    START = "start"
    STOP = "stop"
    RESTART = "restart"
    SCALE = "scale"
    EXTEND_TTL = "extend_ttl"
    DELETE = "delete"
    HIBERNATE = "hibernate"
    WAKE = "wake"


@dataclass
class LifecyclePolicy:
    """Lifecycle policy for an environment"""
    ttl_hours: Optional[int] = None
    auto_stop_enabled: bool = False
    auto_stop_schedule: Optional[str] = None  # Cron expression
    auto_start_schedule: Optional[str] = None  # Cron expression
    weekend_shutdown: bool = False
    idle_timeout_minutes: Optional[int] = None
    max_extensions: int = 3
    extension_hours: int = 24
    notify_before_action_minutes: int = 30
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "ttl_hours": self.ttl_hours,
            "auto_stop_enabled": self.auto_stop_enabled,
            "auto_stop_schedule": self.auto_stop_schedule,
            "auto_start_schedule": self.auto_start_schedule,
            "weekend_shutdown": self.weekend_shutdown,
            "idle_timeout_minutes": self.idle_timeout_minutes,
            "max_extensions": self.max_extensions,
            "extension_hours": self.extension_hours,
            "notify_before_action_minutes": self.notify_before_action_minutes
        }


@dataclass
class LifecycleEvent:
    """Lifecycle event record"""
    event_id: str
    infrastructure_id: str
    action: LifecycleAction
    state_before: LifecycleState
    state_after: LifecycleState
    triggered_by: str  # user, schedule, policy, system
    user_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    details: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "infrastructure_id": self.infrastructure_id,
            "action": self.action.value,
            "state_before": self.state_before.value,
            "state_after": self.state_after.value,
            "triggered_by": self.triggered_by,
            "user_id": self.user_id,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details
        }


@dataclass
class EnvironmentLifecycle:
    """Environment lifecycle state"""
    infrastructure_id: str
    state: LifecycleState
    policy: LifecyclePolicy
    
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    last_activity_at: Optional[datetime] = None
    scheduled_action: Optional[LifecycleAction] = None
    scheduled_action_at: Optional[datetime] = None
    
    extensions_used: int = 0
    owner_email: Optional[str] = None
    
    events: List[LifecycleEvent] = field(default_factory=list)
    
    def __post_init__(self):
        if self.policy.ttl_hours and not self.expires_at:
            self.expires_at = self.created_at + timedelta(hours=self.policy.ttl_hours)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "infrastructure_id": self.infrastructure_id,
            "state": self.state.value,
            "policy": self.policy.to_dict(),
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "last_activity_at": self.last_activity_at.isoformat() if self.last_activity_at else None,
            "scheduled_action": self.scheduled_action.value if self.scheduled_action else None,
            "scheduled_action_at": self.scheduled_action_at.isoformat() if self.scheduled_action_at else None,
            "extensions_used": self.extensions_used,
            "owner_email": self.owner_email,
            "time_remaining": self._get_time_remaining()
        }
    
    def _get_time_remaining(self) -> Optional[Dict[str, int]]:
        if not self.expires_at:
            return None
        
        remaining = self.expires_at - datetime.utcnow()
        if remaining.total_seconds() <= 0:
            return {"hours": 0, "minutes": 0}
        
        hours = int(remaining.total_seconds() // 3600)
        minutes = int((remaining.total_seconds() % 3600) // 60)
        return {"hours": hours, "minutes": minutes}


class LifecycleManager:
    """Manages environment lifecycles"""
    
    def __init__(self):
        self._lifecycles: Dict[str, EnvironmentLifecycle] = {}
        self._event_counter = 0
    
    def create_lifecycle(
        self,
        infrastructure_id: str,
        policy: Optional[LifecyclePolicy] = None,
        owner_email: Optional[str] = None
    ) -> EnvironmentLifecycle:
        """Create lifecycle tracking for an environment"""
        if policy is None:
            policy = LifecyclePolicy()
        
        lifecycle = EnvironmentLifecycle(
            infrastructure_id=infrastructure_id,
            state=LifecycleState.PENDING,
            policy=policy,
            owner_email=owner_email
        )
        
        self._lifecycles[infrastructure_id] = lifecycle
        
        self._record_event(
            lifecycle,
            LifecycleAction.START,
            LifecycleState.PENDING,
            LifecycleState.PENDING,
            "system"
        )
        
        logger.info(f"Created lifecycle for: {infrastructure_id}")
        return lifecycle
    
    def get_lifecycle(self, infrastructure_id: str) -> Optional[EnvironmentLifecycle]:
        """Get lifecycle for an environment"""
        return self._lifecycles.get(infrastructure_id)
    
    def update_state(
        self,
        infrastructure_id: str,
        new_state: LifecycleState,
        triggered_by: str = "system",
        user_id: Optional[str] = None
    ) -> Optional[EnvironmentLifecycle]:
        """Update environment state"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if not lifecycle:
            return None
        
        old_state = lifecycle.state
        lifecycle.state = new_state
        
        # Determine action based on state transition
        action = self._determine_action(old_state, new_state)
        
        self._record_event(
            lifecycle,
            action,
            old_state,
            new_state,
            triggered_by,
            user_id
        )
        
        logger.info(f"Updated state for {infrastructure_id}: {old_state.value} -> {new_state.value}")
        return lifecycle
    
    def extend_ttl(
        self,
        infrastructure_id: str,
        hours: Optional[int] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Extend environment TTL"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if not lifecycle:
            return {"success": False, "error": "Environment not found"}
        
        if lifecycle.extensions_used >= lifecycle.policy.max_extensions:
            return {
                "success": False,
                "error": f"Maximum extensions ({lifecycle.policy.max_extensions}) reached"
            }
        
        extension_hours = hours or lifecycle.policy.extension_hours
        
        if lifecycle.expires_at:
            lifecycle.expires_at += timedelta(hours=extension_hours)
        else:
            lifecycle.expires_at = datetime.utcnow() + timedelta(hours=extension_hours)
        
        lifecycle.extensions_used += 1
        
        self._record_event(
            lifecycle,
            LifecycleAction.EXTEND_TTL,
            lifecycle.state,
            lifecycle.state,
            "user",
            user_id,
            {"extension_hours": extension_hours}
        )
        
        logger.info(f"Extended TTL for {infrastructure_id} by {extension_hours} hours")
        
        return {
            "success": True,
            "new_expires_at": lifecycle.expires_at.isoformat(),
            "extensions_remaining": lifecycle.policy.max_extensions - lifecycle.extensions_used
        }
    
    def schedule_action(
        self,
        infrastructure_id: str,
        action: LifecycleAction,
        scheduled_at: datetime,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Schedule a lifecycle action"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if not lifecycle:
            return {"success": False, "error": "Environment not found"}
        
        lifecycle.scheduled_action = action
        lifecycle.scheduled_action_at = scheduled_at
        
        self._record_event(
            lifecycle,
            action,
            lifecycle.state,
            LifecycleState.SCHEDULED_STOP if action == LifecycleAction.STOP else lifecycle.state,
            "user",
            user_id,
            {"scheduled_at": scheduled_at.isoformat()}
        )
        
        logger.info(f"Scheduled {action.value} for {infrastructure_id} at {scheduled_at}")
        
        return {
            "success": True,
            "action": action.value,
            "scheduled_at": scheduled_at.isoformat()
        }
    
    def cancel_scheduled_action(
        self,
        infrastructure_id: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Cancel a scheduled action"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if not lifecycle:
            return {"success": False, "error": "Environment not found"}
        
        if not lifecycle.scheduled_action:
            return {"success": False, "error": "No scheduled action"}
        
        cancelled_action = lifecycle.scheduled_action
        lifecycle.scheduled_action = None
        lifecycle.scheduled_action_at = None
        
        if lifecycle.state in [LifecycleState.SCHEDULED_STOP, LifecycleState.SCHEDULED_DELETE]:
            lifecycle.state = LifecycleState.ACTIVE
        
        logger.info(f"Cancelled scheduled {cancelled_action.value} for {infrastructure_id}")
        
        return {
            "success": True,
            "cancelled_action": cancelled_action.value
        }
    
    def record_activity(self, infrastructure_id: str) -> None:
        """Record activity to reset idle timeout"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if lifecycle:
            lifecycle.last_activity_at = datetime.utcnow()
    
    def get_expiring_environments(
        self,
        within_hours: int = 24
    ) -> List[EnvironmentLifecycle]:
        """Get environments expiring within specified hours"""
        threshold = datetime.utcnow() + timedelta(hours=within_hours)
        
        expiring = []
        for lifecycle in self._lifecycles.values():
            if lifecycle.expires_at and lifecycle.expires_at <= threshold:
                if lifecycle.state not in [LifecycleState.DELETED, LifecycleState.DELETING]:
                    expiring.append(lifecycle)
        
        return sorted(expiring, key=lambda x: x.expires_at)
    
    def get_idle_environments(
        self,
        idle_minutes: int = 60
    ) -> List[EnvironmentLifecycle]:
        """Get environments that have been idle"""
        threshold = datetime.utcnow() - timedelta(minutes=idle_minutes)
        
        idle = []
        for lifecycle in self._lifecycles.values():
            if lifecycle.state == LifecycleState.ACTIVE:
                if lifecycle.last_activity_at and lifecycle.last_activity_at < threshold:
                    idle.append(lifecycle)
                elif not lifecycle.last_activity_at:
                    # No activity recorded, check creation time
                    if lifecycle.created_at < threshold:
                        idle.append(lifecycle)
        
        return idle
    
    def get_events(
        self,
        infrastructure_id: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get lifecycle events for an environment"""
        lifecycle = self._lifecycles.get(infrastructure_id)
        if not lifecycle:
            return []
        
        events = sorted(lifecycle.events, key=lambda x: x.timestamp, reverse=True)
        return [e.to_dict() for e in events[:limit]]
    
    def _record_event(
        self,
        lifecycle: EnvironmentLifecycle,
        action: LifecycleAction,
        state_before: LifecycleState,
        state_after: LifecycleState,
        triggered_by: str,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a lifecycle event"""
        self._event_counter += 1
        
        event = LifecycleEvent(
            event_id=f"evt-{self._event_counter:08d}",
            infrastructure_id=lifecycle.infrastructure_id,
            action=action,
            state_before=state_before,
            state_after=state_after,
            triggered_by=triggered_by,
            user_id=user_id,
            details=details or {}
        )
        
        lifecycle.events.append(event)
    
    def _determine_action(
        self,
        old_state: LifecycleState,
        new_state: LifecycleState
    ) -> LifecycleAction:
        """Determine action based on state transition"""
        if new_state == LifecycleState.ACTIVE:
            if old_state in [LifecycleState.STOPPED, LifecycleState.PENDING]:
                return LifecycleAction.START
            return LifecycleAction.WAKE
        elif new_state == LifecycleState.STOPPED:
            return LifecycleAction.STOP
        elif new_state in [LifecycleState.DELETING, LifecycleState.DELETED]:
            return LifecycleAction.DELETE
        return LifecycleAction.START


# Global instance
_manager: Optional[LifecycleManager] = None


def get_lifecycle_manager() -> LifecycleManager:
    """Get the global lifecycle manager instance"""
    global _manager
    if _manager is None:
        _manager = LifecycleManager()
    return _manager
