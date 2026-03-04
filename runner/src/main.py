#!/usr/bin/env python
"""ClawChat Runner 启动入口"""
import asyncio
import os
import signal
import sys
from pathlib import Path
from src.config import load_config
from src.llm import create_gateway
from src.agent import AgentRunner
from src.tools import create_default_registry
from src.tools.tavily import TavilySearchTool
from src.server.ws import RunnerServer
from src.services.amap import AmapClient
from src.services.scheduler import SchedulerService
from src.services.daily_report import DailyReportService
from src.services.push_service import PushService
from src.utils import log_info, log_error


async def main():
    config = load_config()
    
    llm_config = config["llm"]
    
    log_info("Runner", "Initializing", {
        "provider": llm_config['provider'],
        "model": llm_config['model']
    })
    
    llm = create_gateway(llm_config)
    
    amap_config = config.get("services", {}).get("amap", {})
    amap_client = None
    if amap_config.get("enabled") and amap_config.get("api_key"):
        amap_client = AmapClient(amap_config["api_key"])
        log_info("Runner", "Amap service enabled")
    
    tools = create_default_registry(config)
    
    memory_config = config.get("memory", {})
    memory_config["openai_api_key"] = llm_config.get("api_key")
    
    skills_config = config.get("skills", {})
    
    runner_config = {
        "llm": llm_config,
        "memory": memory_config,
        "skills": skills_config,
        "security": config.get("security", {})
    }
    
    runner = AgentRunner(
        llm=llm,
        tools=tools,
        config=runner_config
    )
    
    if amap_client:
        runner.set_amap_client(amap_client)
    
    log_info("Runner", "Memory config", {
        "embedding_provider": memory_config.get("embedding_provider", "openai"),
        "embedding_model": memory_config.get("embedding_model", "text-embedding-3-small")
    })
    
    scheduler = None
    push_service = None
    daily_report_service = None
    
    tavily_config = config.get("services", {}).get("tavily", {})
    daily_report_config = config.get("channels", {}).get("feishu", {}).get("dailyReport", {})
    feishu_config = config.get("channels", {}).get("feishu", {})
    dingtalk_config = config.get("channels", {}).get("dingtalk", {})
    
    if tavily_config.get("api_key"):
        tavily_tool = TavilySearchTool(tavily_config["api_key"])
        
        feishu_drive_config = None
        feishu_app_id = feishu_config.get("app_id") or feishu_config.get("appId") or os.getenv("FEISHU_APP_ID")
        feishu_app_secret = feishu_config.get("app_secret") or feishu_config.get("appSecret") or os.getenv("FEISHU_APP_SECRET")
        
        log_info("Runner", "Feishu drive config check", {
            "uploadToDrive": daily_report_config.get("uploadToDrive"),
            "has_app_id": bool(feishu_app_id),
            "has_app_secret": bool(feishu_app_secret),
            "app_id_length": len(feishu_app_id) if feishu_app_id else 0
        })
        
        if daily_report_config.get("uploadToDrive") and feishu_app_id and feishu_app_secret:
            feishu_drive_config = {
                "app_id": feishu_app_id,
                "app_secret": feishu_app_secret,
                "domain": feishu_config.get("domain", "feishu")
            }
            log_info("Runner", "Feishu drive config created")
        
        dingtalk_drive_config = None
        dingtalk_drive_settings = dingtalk_config.get("drive", {})
        dingtalk_app_key = dingtalk_config.get("clientId") or dingtalk_config.get("client_id") or os.getenv("DINGTALK_CLIENT_ID")
        dingtalk_app_secret = dingtalk_config.get("clientSecret") or dingtalk_config.get("client_secret") or os.getenv("DINGTALK_CLIENT_SECRET")
        
        if dingtalk_drive_settings.get("enabled") and dingtalk_app_key and dingtalk_app_secret:
            dingtalk_drive_config = {
                "app_key": dingtalk_app_key,
                "app_secret": dingtalk_app_secret,
                "folder_name": dingtalk_drive_settings.get("folderName", "AI日报")
            }
            log_info("Runner", "Dingtalk drive config created")
        
        daily_report_service = DailyReportService(tavily_tool, llm, feishu_drive_config, dingtalk_drive_config)
        await daily_report_service.initialize()
        runner.set_daily_report_service(daily_report_service)
        log_info("Runner", "Daily report service initialized")
        
        if daily_report_config.get("enabled"):
            scheduler = SchedulerService()
            await scheduler.initialize()
            
            push_service = PushService()
            await push_service.initialize()
            
            schedule = daily_report_config.get("schedule", "0 8 * * *")
            parts = schedule.split()
            hour = int(parts[1]) if len(parts) > 1 else 8
            minute = int(parts[0]) if len(parts) > 0 else 0
            
            target_user_id = daily_report_config.get("targetUserId", "")
            drive_folder_path = daily_report_config.get("driveFolderPath", "我的文件夹/AI日报")
            drive_permission_user_id = daily_report_config.get("drivePermissionUserId", "") or os.getenv("FEISHU_DRIVE_PERMISSION_USER_ID", "")
            
            async def send_daily_report():
                try:
                    report, local_path, feishu_token = await daily_report_service.generate_and_upload_report(
                        output_dir="./data/daily_reports",
                        feishu_folder_path=drive_folder_path,
                        upload_to_feishu=daily_report_config.get("uploadToDrive", False),
                        permission_user_id=drive_permission_user_id
                    )
                    content = daily_report_service.format_report(report)
                    log_info("Runner", "Daily report generated", {
                        "date": report.date,
                        "local_path": local_path,
                        "feishu_token": feishu_token
                    })
                    
                    if target_user_id:
                        log_info("Runner", "Daily report ready for push", {
                            "target_user": target_user_id,
                            "content_length": len(content)
                        })
                except Exception as e:
                    log_error("Runner", "Failed to generate daily report", {"error": str(e)})
            
            scheduler.add_daily_job("daily_report", send_daily_report, hour, minute)
            log_info("Runner", "Daily report scheduled", {"schedule": f"{hour:02d}:{minute:02d}"})
    
    server_config = config["runner"]
    server = RunnerServer(
        host=server_config["host"],
        port=server_config["port"],
        runner=runner
    )
    
    log_info("Runner", "Server starting", {"host": server_config['host'], "port": server_config['port']})
    await server.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log_info("Runner", "Shutting down gracefully")
        sys.exit(0)
