#!/usr/bin/env python
"""ClawChat Runner 启动入口"""
import asyncio
import signal
import sys
from src.config import load_config
from src.llm import LLMClient
from src.agent import AgentRunner
from src.tools import ToolRegistry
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
    
    llm = LLMClient(
        provider=llm_config["provider"],
        model=llm_config["model"],
        api_key=llm_config["api_key"],
        extra_config={"endpoint": llm_config.get("endpoint")}
    )
    
    amap_api_key = None
    amap_client = None
    if config.get("services", {}).get("amap", {}).get("enabled"):
        amap_api_key = config["services"]["amap"].get("api_key")
        if amap_api_key:
            amap_client = AmapClient(amap_api_key)
            log_info("Runner", "Amap service enabled")
    
    tools = ToolRegistry(config["security"]["file"], amap_api_key=amap_api_key)
    
    runner = AgentRunner(llm=llm, tools=tools)
    
    if amap_client:
        runner.set_amap_client(amap_client)
    
    runner_config = config["runner"]
    server = RunnerServer(
        host=runner_config["host"],
        port=runner_config["port"],
        runner=runner
    )
    
    log_info("Runner", "Server starting", {"host": runner_config['host'], "port": runner_config['port']})
    await server.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log_info("Runner", "Shutting down gracefully")
        sys.exit(0)
