#!/usr/bin/env python
"""ClawChat Runner 启动入口"""
import asyncio
import signal
import sys
from pathlib import Path
from src.config import load_config
from src.llm import create_gateway
from src.agent import AgentRunner
from src.tools import create_default_registry
from src.server.ws import RunnerServer
from src.services.amap import AmapClient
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
    skills_config["llm_gateway"] = llm
    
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
