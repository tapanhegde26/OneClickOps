"""
SSM Platform - Observability Service
Phase 4: Platform Engineering

Metrics, logging, and tracing integration.

Author: Platform Engineering Team
Date: 2024
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import time
from contextlib import contextmanager

from app.core.logging import get_logger

logger = get_logger(__name__)


class MetricType(str, Enum):
    """Metric types"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


@dataclass
class Metric:
    """Metric data point"""
    name: str
    value: float
    metric_type: MetricType
    labels: Dict[str, str] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    unit: str = ""
    description: str = ""


@dataclass
class TraceSpan:
    """Distributed trace span"""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    operation_name: str
    service_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    status: str = "ok"
    tags: Dict[str, str] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    
    def finish(self):
        """Finish the span"""
        self.end_time = datetime.utcnow()
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
    
    def add_log(self, message: str, level: str = "info"):
        """Add log to span"""
        self.logs.append({
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message
        })
    
    def set_error(self, error: str):
        """Mark span as error"""
        self.status = "error"
        self.tags["error"] = "true"
        self.tags["error.message"] = error
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "operation_name": self.operation_name,
            "service_name": self.service_name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "tags": self.tags,
            "logs": self.logs
        }


class MetricsCollector:
    """Collects and exposes metrics"""
    
    def __init__(self):
        self._metrics: Dict[str, List[Metric]] = {}
        self._counters: Dict[str, float] = {}
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, List[float]] = {}
    
    def counter(
        self,
        name: str,
        value: float = 1,
        labels: Optional[Dict[str, str]] = None,
        description: str = ""
    ):
        """Increment a counter"""
        key = self._make_key(name, labels)
        self._counters[key] = self._counters.get(key, 0) + value
        
        self._record_metric(Metric(
            name=name,
            value=self._counters[key],
            metric_type=MetricType.COUNTER,
            labels=labels or {},
            description=description
        ))
    
    def gauge(
        self,
        name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
        description: str = ""
    ):
        """Set a gauge value"""
        key = self._make_key(name, labels)
        self._gauges[key] = value
        
        self._record_metric(Metric(
            name=name,
            value=value,
            metric_type=MetricType.GAUGE,
            labels=labels or {},
            description=description
        ))
    
    def histogram(
        self,
        name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
        description: str = ""
    ):
        """Record a histogram value"""
        key = self._make_key(name, labels)
        if key not in self._histograms:
            self._histograms[key] = []
        self._histograms[key].append(value)
        
        self._record_metric(Metric(
            name=name,
            value=value,
            metric_type=MetricType.HISTOGRAM,
            labels=labels or {},
            description=description
        ))
    
    @contextmanager
    def timer(self, name: str, labels: Optional[Dict[str, str]] = None):
        """Context manager for timing operations"""
        start = time.time()
        try:
            yield
        finally:
            duration = (time.time() - start) * 1000  # ms
            self.histogram(f"{name}_duration_ms", duration, labels)
    
    def _make_key(self, name: str, labels: Optional[Dict[str, str]]) -> str:
        """Create unique key for metric"""
        if not labels:
            return name
        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"
    
    def _record_metric(self, metric: Metric):
        """Record metric for history"""
        if metric.name not in self._metrics:
            self._metrics[metric.name] = []
        self._metrics[metric.name].append(metric)
        
        # Keep only last 1000 data points per metric
        if len(self._metrics[metric.name]) > 1000:
            self._metrics[metric.name] = self._metrics[metric.name][-1000:]
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all current metrics"""
        return {
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {
                k: {
                    "count": len(v),
                    "sum": sum(v),
                    "avg": sum(v) / len(v) if v else 0,
                    "min": min(v) if v else 0,
                    "max": max(v) if v else 0
                }
                for k, v in self._histograms.items()
            }
        }
    
    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format"""
        lines = []
        
        for key, value in self._counters.items():
            name = key.split("{")[0]
            labels = key[len(name):] if "{" in key else ""
            lines.append(f"# TYPE {name} counter")
            lines.append(f"{name}{labels} {value}")
        
        for key, value in self._gauges.items():
            name = key.split("{")[0]
            labels = key[len(name):] if "{" in key else ""
            lines.append(f"# TYPE {name} gauge")
            lines.append(f"{name}{labels} {value}")
        
        for key, values in self._histograms.items():
            name = key.split("{")[0]
            labels = key[len(name):] if "{" in key else ""
            lines.append(f"# TYPE {name} histogram")
            lines.append(f"{name}_count{labels} {len(values)}")
            lines.append(f"{name}_sum{labels} {sum(values)}")
        
        return "\n".join(lines)


class TracingService:
    """Distributed tracing service"""
    
    def __init__(self, service_name: str = "ssm-platform"):
        self.service_name = service_name
        self._traces: Dict[str, List[TraceSpan]] = {}
        self._span_counter = 0
    
    def _generate_id(self) -> str:
        """Generate unique ID"""
        import uuid
        return uuid.uuid4().hex[:16]
    
    def start_trace(self, operation_name: str, tags: Optional[Dict[str, str]] = None) -> TraceSpan:
        """Start a new trace"""
        trace_id = self._generate_id()
        span_id = self._generate_id()
        
        span = TraceSpan(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=None,
            operation_name=operation_name,
            service_name=self.service_name,
            start_time=datetime.utcnow(),
            tags=tags or {}
        )
        
        self._traces[trace_id] = [span]
        return span
    
    def start_span(
        self,
        trace_id: str,
        parent_span_id: str,
        operation_name: str,
        tags: Optional[Dict[str, str]] = None
    ) -> TraceSpan:
        """Start a child span"""
        span_id = self._generate_id()
        
        span = TraceSpan(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            operation_name=operation_name,
            service_name=self.service_name,
            start_time=datetime.utcnow(),
            tags=tags or {}
        )
        
        if trace_id in self._traces:
            self._traces[trace_id].append(span)
        else:
            self._traces[trace_id] = [span]
        
        return span
    
    @contextmanager
    def trace(self, operation_name: str, tags: Optional[Dict[str, str]] = None):
        """Context manager for tracing"""
        span = self.start_trace(operation_name, tags)
        try:
            yield span
        except Exception as e:
            span.set_error(str(e))
            raise
        finally:
            span.finish()
    
    def get_trace(self, trace_id: str) -> Optional[List[Dict[str, Any]]]:
        """Get trace by ID"""
        spans = self._traces.get(trace_id)
        if spans:
            return [s.to_dict() for s in spans]
        return None
    
    def get_recent_traces(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent traces"""
        all_traces = []
        for trace_id, spans in list(self._traces.items())[-limit:]:
            root_span = next((s for s in spans if s.parent_span_id is None), None)
            if root_span:
                all_traces.append({
                    "trace_id": trace_id,
                    "operation": root_span.operation_name,
                    "duration_ms": root_span.duration_ms,
                    "status": root_span.status,
                    "span_count": len(spans),
                    "start_time": root_span.start_time.isoformat()
                })
        return all_traces


class HealthChecker:
    """Health check service"""
    
    def __init__(self):
        self._checks: Dict[str, callable] = {}
    
    def register_check(self, name: str, check_func: callable):
        """Register a health check"""
        self._checks[name] = check_func
    
    async def check_all(self) -> Dict[str, Any]:
        """Run all health checks"""
        results = {}
        all_healthy = True
        
        for name, check_func in self._checks.items():
            try:
                start = time.time()
                result = await check_func() if asyncio.iscoroutinefunction(check_func) else check_func()
                duration = (time.time() - start) * 1000
                
                results[name] = {
                    "status": "healthy" if result else "unhealthy",
                    "duration_ms": round(duration, 2)
                }
                if not result:
                    all_healthy = False
            except Exception as e:
                results[name] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
                all_healthy = False
        
        return {
            "status": "healthy" if all_healthy else "unhealthy",
            "checks": results,
            "timestamp": datetime.utcnow().isoformat()
        }


class ObservabilityService:
    """Combined observability service"""
    
    def __init__(self, service_name: str = "ssm-platform"):
        self.metrics = MetricsCollector()
        self.tracing = TracingService(service_name)
        self.health = HealthChecker()
        
        # Register default health checks
        self._register_default_checks()
    
    def _register_default_checks(self):
        """Register default health checks"""
        def check_memory():
            import psutil
            return psutil.virtual_memory().percent < 90
        
        def check_disk():
            import psutil
            return psutil.disk_usage('/').percent < 90
        
        try:
            import psutil
            self.health.register_check("memory", check_memory)
            self.health.register_check("disk", check_disk)
        except ImportError:
            pass
    
    # Convenience methods
    def record_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float
    ):
        """Record HTTP request metrics"""
        labels = {"method": method, "path": path, "status": str(status_code)}
        
        self.metrics.counter("http_requests_total", labels=labels)
        self.metrics.histogram("http_request_duration_ms", duration_ms, labels=labels)
        
        if status_code >= 500:
            self.metrics.counter("http_errors_total", labels={"type": "server_error"})
        elif status_code >= 400:
            self.metrics.counter("http_errors_total", labels={"type": "client_error"})
    
    def record_task(
        self,
        task_name: str,
        status: str,
        duration_ms: float
    ):
        """Record Celery task metrics"""
        labels = {"task": task_name, "status": status}
        
        self.metrics.counter("celery_tasks_total", labels=labels)
        self.metrics.histogram("celery_task_duration_ms", duration_ms, labels={"task": task_name})
    
    def record_infrastructure_event(
        self,
        event_type: str,
        cloud_provider: str,
        status: str
    ):
        """Record infrastructure event"""
        labels = {
            "event_type": event_type,
            "cloud_provider": cloud_provider,
            "status": status
        }
        self.metrics.counter("infrastructure_events_total", labels=labels)
    
    def set_active_infrastructures(self, count: int, cloud_provider: str):
        """Set gauge for active infrastructures"""
        self.metrics.gauge(
            "active_infrastructures",
            count,
            labels={"cloud_provider": cloud_provider}
        )


# Import asyncio for health checks
import asyncio

# Global instance
_observability: Optional[ObservabilityService] = None


def get_observability() -> ObservabilityService:
    """Get the global observability service"""
    global _observability
    if _observability is None:
        _observability = ObservabilityService()
    return _observability
