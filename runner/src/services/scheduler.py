"""
定时任务调度服务
"""

import asyncio
from datetime import datetime
from typing import Callable, Dict, Any, Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .base import BaseService
from ..utils import log_info, log_error


class SchedulerService(BaseService):
    """定时任务调度服务"""
    
    name = "scheduler"
    version = "1.0.0"
    
    def __init__(self):
        super().__init__()
        self.scheduler = AsyncIOScheduler()
        self._jobs: Dict[str, str] = {}
    
    async def initialize(self) -> None:
        self.scheduler.start()
        log_info("SchedulerService", "Scheduler started")
    
    async def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)
        log_info("SchedulerService", "Scheduler stopped")
    
    def add_daily_job(
        self, 
        job_id: str, 
        job_func: Callable, 
        hour: int = 8, 
        minute: int = 0,
        **kwargs
    ) -> None:
        trigger = CronTrigger(hour=hour, minute=minute)
        self.scheduler.add_job(
            job_func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True
        )
        self._jobs[job_id] = f"{hour:02d}:{minute:02d}"
        log_info("SchedulerService", "Daily job added", {
            "job_id": job_id, 
            "schedule": f"{hour:02d}:{minute:02d}"
        })
    
    def add_cron_job(
        self, 
        job_id: str, 
        job_func: Callable, 
        cron_expr: str,
        **kwargs
    ) -> None:
        parts = cron_expr.split()
        if len(parts) == 5:
            trigger = CronTrigger(
                minute=parts[0],
                hour=parts[1],
                day=parts[2],
                month=parts[3],
                day_of_week=parts[4]
            )
        else:
            raise ValueError(f"Invalid cron expression: {cron_expr}")
        
        self.scheduler.add_job(
            job_func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True
        )
        self._jobs[job_id] = cron_expr
        log_info("SchedulerService", "Cron job added", {
            "job_id": job_id, 
            "schedule": cron_expr
        })
    
    def add_interval_job(
        self,
        job_id: str,
        job_func: Callable,
        seconds: int = 60,
        **kwargs
    ) -> None:
        from apscheduler.triggers.interval import IntervalTrigger
        trigger = IntervalTrigger(seconds=seconds)
        self.scheduler.add_job(
            job_func,
            trigger=trigger,
            id=job_id,
            kwargs=kwargs,
            replace_existing=True
        )
        self._jobs[job_id] = f"interval:{seconds}s"
        log_info("SchedulerService", "Interval job added", {
            "job_id": job_id,
            "interval": f"{seconds}s"
        })
    
    def remove_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self.scheduler.remove_job(job_id)
            del self._jobs[job_id]
            log_info("SchedulerService", "Job removed", {"job_id": job_id})
            return True
        return False
    
    def list_jobs(self) -> Dict[str, str]:
        return self._jobs.copy()
    
    def get_job(self, job_id: str) -> Optional[Any]:
        return self.scheduler.get_job(job_id)
    
    async def run_job_now(self, job_id: str) -> bool:
        job = self.scheduler.get_job(job_id)
        if job:
            try:
                if asyncio.iscoroutinefunction(job.func):
                    await job.func(**job.kwargs)
                else:
                    job.func(**job.kwargs)
                return True
            except Exception as e:
                log_error("SchedulerService", "Failed to run job", {
                    "job_id": job_id,
                    "error": str(e)
                })
                return False
        return False
    
    def pause_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self.scheduler.pause_job(job_id)
            log_info("SchedulerService", "Job paused", {"job_id": job_id})
            return True
        return False
    
    def resume_job(self, job_id: str) -> bool:
        if job_id in self._jobs:
            self.scheduler.resume_job(job_id)
            log_info("SchedulerService", "Job resumed", {"job_id": job_id})
            return True
        return False


__all__ = ["SchedulerService"]
