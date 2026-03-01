"""
调度器服务测试
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from src.services.scheduler import SchedulerService


@pytest.mark.asyncio
async def test_scheduler_initialize():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    assert scheduler.scheduler.running == True
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_add_daily_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    scheduler.add_daily_job("test_job", test_job, hour=8, minute=30)
    
    jobs = scheduler.list_jobs()
    assert "test_job" in jobs
    assert jobs["test_job"] == "08:30"
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_add_cron_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    scheduler.add_cron_job("cron_job", test_job, "0 8 * * *")
    
    jobs = scheduler.list_jobs()
    assert "cron_job" in jobs
    assert jobs["cron_job"] == "0 8 * * *"
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_add_interval_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    scheduler.add_interval_job("interval_job", test_job, seconds=60)
    
    jobs = scheduler.list_jobs()
    assert "interval_job" in jobs
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_remove_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    scheduler.add_daily_job("job_to_remove", test_job)
    
    result = scheduler.remove_job("job_to_remove")
    assert result == True
    
    jobs = scheduler.list_jobs()
    assert "job_to_remove" not in jobs
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_remove_nonexistent_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    result = scheduler.remove_job("nonexistent_job")
    assert result == False
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_pause_and_resume_job():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    scheduler.add_daily_job("pause_test_job", test_job)
    
    pause_result = scheduler.pause_job("pause_test_job")
    assert pause_result == True
    
    resume_result = scheduler.resume_job("pause_test_job")
    assert resume_result == True
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_run_job_now():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    call_count = 0
    
    async def test_job():
        nonlocal call_count
        call_count += 1
    
    scheduler.add_daily_job("immediate_job", test_job)
    
    result = await scheduler.run_job_now("immediate_job")
    assert result == True
    assert call_count == 1
    
    await scheduler.shutdown()


@pytest.mark.asyncio
async def test_invalid_cron_expression():
    scheduler = SchedulerService()
    await scheduler.initialize()
    
    async def test_job():
        pass
    
    with pytest.raises(ValueError):
        scheduler.add_cron_job("invalid_job", test_job, "invalid")
    
    await scheduler.shutdown()
