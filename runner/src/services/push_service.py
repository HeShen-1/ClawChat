"""
消息推送服务 - 用于向各平台推送消息
"""

import asyncio
from typing import Optional, Dict, Any
from .base import BaseService
from ..utils import log_info, log_error


class PushService(BaseService):
    """消息推送服务"""
    
    name = "push_service"
    version = "1.0.0"
    
    def __init__(self, rpc_client=None):
        super().__init__()
        self.rpc_client = rpc_client
        self._feishu_channel = None
    
    async def initialize(self) -> None:
        log_info("PushService", "Service initialized")
    
    async def shutdown(self) -> None:
        log_info("PushService", "Service shutdown")
    
    def set_feishu_channel(self, channel) -> None:
        self._feishu_channel = channel
        log_info("PushService", "Feishu channel set")
    
    async def push_to_feishu(
        self, 
        user_id: str, 
        content: str, 
        title: str = "",
        target_type: str = "private"
    ) -> bool:
        if self._feishu_channel is None:
            log_error("PushService", "Feishu channel not configured")
            return False
        
        try:
            if title:
                result = await self._feishu_channel.sendRichText(
                    user_id,
                    target_type,
                    title,
                    content
                )
            else:
                result = await self._feishu_channel.sendMessage(
                    user_id,
                    target_type,
                    content
                )
            
            if result:
                log_info("PushService", "Message pushed to Feishu", {
                    "user_id": user_id,
                    "has_title": bool(title)
                })
                return True
            else:
                log_error("PushService", "Failed to push message to Feishu", {
                    "user_id": user_id
                })
                return False
                
        except Exception as e:
            log_error("PushService", "Failed to push message", {"error": str(e)})
            return False
    
    async def push_daily_report(self, user_id: str, report_data: Dict[str, Any]) -> bool:
        if self._feishu_channel is None:
            log_error("PushService", "Feishu channel not configured")
            return False
        
        try:
            result = await self._feishu_channel.sendDailyReport(
                user_id,
                "private",
                report_data
            )
            
            if result:
                log_info("PushService", "Daily report pushed to Feishu", {
                    "user_id": user_id,
                    "date": report_data.get("date")
                })
                return True
            else:
                log_error("PushService", "Failed to push daily report", {
                    "user_id": user_id
                })
                return False
                
        except Exception as e:
            log_error("PushService", "Failed to push daily report", {"error": str(e)})
            return False


__all__ = ["PushService"]
